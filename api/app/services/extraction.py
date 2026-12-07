"""Pipeline d'extraction d'offres (images, PDF texte/scanné/mixte, texte brut) + validation Pydantic."""

import uuid
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.storage import resolve_storage_path
from app.models.entities import FileRecord, JobPosting, JobPostingSkill, Skill
from app.schemas.jobs import JobExtraction, MultiJobExtraction
from app.services.model_clients import ModelClients
from app.services.pdf_router import analyze_pdf, pdf_pages_to_images, preprocess_image


def normalize_skill_name(name: str) -> str:
    """Nettoie un libellé de compétence pour la recherche canonique."""
    return " ".join(name.strip().split())


def get_or_create_skill(db: Session, raw_name: str, clients: ModelClients) -> Skill | None:
    """Résout une compétence via son nom canonique ou ses alias, ou la crée."""
    cleaned = normalize_skill_name(raw_name)
    if not cleaned:
        return None
    lowered = cleaned.lower()

    all_skills = db.scalars(select(Skill)).all()
    for skill in all_skills:
        if skill.name.lower() == lowered:
            return skill
        if any(alias.lower() == lowered for alias in (skill.aliases or [])):
            return skill

    emb = clients.embed_texts([cleaned])[0]
    new_skill = Skill(name=cleaned, aliases=[], embedding=emb)
    db.add(new_skill)
    db.flush()
    return new_skill


def _is_meaningful_extraction(item: JobExtraction) -> bool:
    """Filtre les pages de couverture ou mentions légales vides."""
    return bool(
        (item.title and item.title.strip())
        or (item.employer and item.employer.strip())
        or item.skills
        or item.requirements
    )


def _validate_postings(raw_items: list[dict], fallback_text: str = "") -> list[JobExtraction]:
    """Valide chaque item brut contre JobExtraction en isolant les erreurs partielles."""
    validated: list[JobExtraction] = []
    try:
        bundle = MultiJobExtraction.model_validate({"postings": raw_items})
        candidates = bundle.postings
    except ValidationError:
        candidates = []
        for item in raw_items:
            try:
                candidates.append(JobExtraction.model_validate(item))
            except ValidationError:
                continue

    for ext in candidates:
        if not ext.raw_text and fallback_text:
            ext.raw_text = fallback_text
        if _is_meaningful_extraction(ext):
            validated.append(ext)
    return validated


def _populate_job_from_extraction(
    db: Session,
    job: JobPosting,
    ext: JobExtraction,
    source_type: str,
    model_version: str,
    clients: ModelClients,
) -> JobPosting:
    """Remplit les champs d'un JobPosting validé, calcule son embedding et lie les compétences."""
    job.source_type = source_type
    job.source_pages = ext.source_pages
    job.title = ext.title
    job.employer = ext.employer
    job.location = ext.location
    job.contract_type = ext.contract_type
    job.min_degree = ext.min_degree
    job.min_experience_years = (
        Decimal(str(ext.min_experience_years)) if ext.min_experience_years is not None else None
    )
    job.languages_required = ext.languages_required
    job.missions = ext.missions
    job.requirements = ext.requirements
    job.deadline = ext.deadline
    job.contact = ext.contact.model_dump()
    job.apply_instructions = ext.apply_instructions
    job.raw_text = ext.raw_text
    job.extracted_json = ext.model_dump(mode="json")
    job.confidence = Decimal(str(round(ext.confidence, 2)))
    job.model_version = model_version
    job.status = "needs_review" if ext.confidence < 0.65 or not ext.title else "extracted"
    job.error_message = None

    summary_text = " ".join(
        filter(
            None,
            [
                ext.title,
                ext.employer,
                ext.location,
                " ".join(ext.skills),
                " ".join(ext.requirements),
                " ".join(ext.missions),
            ],
        )
    )
    if summary_text.strip():
        job.embedding = clients.embed_texts([summary_text])[0]

    # Réinitialise les liens skills si déjà existants
    for existing_link in list(job.skills):
        db.delete(existing_link)
    db.flush()

    seen_skill_ids: set[int] = set()
    for skill_name in ext.skills:
        skill = get_or_create_skill(db, skill_name, clients)
        if skill and skill.id not in seen_skill_ids:
            seen_skill_ids.add(skill.id)
            db.add(JobPostingSkill(job_posting_id=job.id, skill_id=skill.id, required=True))

    return job


def process_text_job(db: Session, job_id: uuid.UUID, raw_text: str) -> None:
    """Extrait et structure une offre soumise en texte brut."""
    settings = get_settings()
    clients = ModelClients()
    job = db.get(JobPosting, job_id)
    if job is None:
        return

    job.status = "processing"
    db.commit()

    try:
        raw_items = clients.extract_jobs_from_text(raw_text)
        validated = _validate_postings(raw_items, fallback_text=raw_text)
        if not validated:
            raise ValueError("Aucune offre exploitable détectée dans le texte fourni.")

        model_ver = f"{settings.LLM_MODEL}@{'mock' if settings.MODEL_PROVIDER == 'mock' else 'v1'}"
        _populate_job_from_extraction(db, job, validated[0], "text", model_ver, clients)
        db.commit()
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()


def process_uploaded_job_file(db: Session, file_id: uuid.UUID, initial_job_id: uuid.UUID) -> None:
    """Traite un fichier uploadé (image ou PDF) et crée/met à jour les JobPosting extraits."""
    settings = get_settings()
    clients = ModelClients()
    file_rec = db.get(FileRecord, file_id)
    initial_job = db.get(JobPosting, initial_job_id)
    if file_rec is None:
        return

    file_rec.processing_status = "processing"
    if initial_job is not None:
        initial_job.status = "processing"
    db.commit()

    try:
        disk_path = resolve_storage_path(file_rec.storage_path)
        source_type = "image"
        model_ver = f"{settings.VLM_MODEL}@{'mock' if settings.MODEL_PROVIDER == 'mock' else 'v1'}"
        extracted: list[JobExtraction] = []

        if file_rec.mime_type == "application/pdf":
            pdf_info = analyze_pdf(str(disk_path))
            file_rec.page_count = pdf_info["page_count"]
            file_rec.pdf_kind = pdf_info["kind"]

            if pdf_info["kind"] == "text":
                source_type = "pdf_text"
                model_ver = f"{settings.LLM_MODEL}@{'mock' if settings.MODEL_PROVIDER == 'mock' else 'v1'}"
                full_text = "\n\n".join(p["text"] for p in pdf_info["pages"] if p["text"])
                raw_items = clients.extract_jobs_from_text(full_text)
                extracted = _validate_postings(raw_items, fallback_text=full_text)
                for ext in extracted:
                    if ext.source_pages is None:
                        ext.source_pages = list(range(1, pdf_info["page_count"] + 1))
            elif pdf_info["kind"] == "scanned":
                source_type = "pdf_scanned"
                page_indexes = [p["index"] for p in pdf_info["pages"]]
                images = pdf_pages_to_images(str(disk_path), page_indexes)
                raw_items = clients.extract_jobs_from_images(images)
                extracted = _validate_postings(raw_items)
            else:
                # PDF mixte : texte pour les pages textuelles + VLM pour les pages scannées
                source_type = "pdf_scanned"
                text_parts = [p["text"] for p in pdf_info["pages"] if p["has_text"]]
                scan_indexes = [p["index"] for p in pdf_info["pages"] if not p["has_text"]]
                if text_parts:
                    extracted.extend(_validate_postings(clients.extract_jobs_from_text("\n\n".join(text_parts))))
                if scan_indexes:
                    images = pdf_pages_to_images(str(disk_path), scan_indexes)
                    extracted.extend(_validate_postings(clients.extract_jobs_from_images(images)))
        else:
            raw_bytes = disk_path.read_bytes()
            clean_png = preprocess_image(raw_bytes)
            raw_items = clients.extract_jobs_from_images([(1, clean_png)])
            extracted = _validate_postings(raw_items)

        if not extracted:
            raise ValueError("Aucune offre d'emploi détectée dans le document.")

        # Met à jour l'enregistrement initial avec la 1re offre, et crée des lignes pour les suivantes
        for idx, ext in enumerate(extracted):
            if idx == 0 and initial_job is not None:
                target_job = initial_job
            else:
                target_job = JobPosting(
                    user_id=file_rec.user_id,
                    file_id=file_rec.id,
                    item_index=idx,
                )
                db.add(target_job)
                db.flush()

            target_job.item_index = idx
            _populate_job_from_extraction(db, target_job, ext, source_type, model_ver, clients)

        file_rec.processing_status = "done"
        file_rec.error_message = None
        db.commit()
    except Exception as exc:
        file_rec.processing_status = "failed"
        file_rec.error_message = str(exc)
        if initial_job is not None:
            initial_job.status = "failed"
            initial_job.error_message = str(exc)
        db.commit()
