"""Routes de gestion des offres d'emploi et des fichiers uploadés (images & PDF)."""

import uuid
from datetime import date

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_and_record_quota, enforce_rate_limit, get_current_user
from app.core.storage import (
    delete_stored_file,
    resolve_storage_path,
    save_bytes_to_storage,
    validate_and_read_upload,
)
from app.models.entities import (
    ExtractionCorrection,
    FileRecord,
    JobPosting,
    JobPostingSkill,
    User,
)
from app.schemas.jobs import (
    Contact,
    FileStatusResponse,
    JobOut,
    JobSummary,
    JobTextCreate,
    JobUpdate,
    UploadAcceptedResponse,
)
from app.services.extraction import get_or_create_skill
from app.services.model_clients import ModelClients
from app.workers.tasks import enqueue_file_extraction, enqueue_text_extraction

router = APIRouter(tags=["jobs"])


def _serialize_job_summary(job: JobPosting) -> JobSummary:
    return JobSummary(
        id=job.id,
        job_id=job.id,
        file_id=job.file_id,
        source_type=job.source_type,
        source_pages=job.source_pages,
        item_index=job.item_index,
        status=job.status,
        title=job.title,
        employer=job.employer,
        location=job.location,
        contract_type=job.contract_type,
        deadline=job.deadline,
        confidence=float(job.confidence) if job.confidence is not None else None,
        created_at=job.created_at,
    )


def _serialize_job_out(job: JobPosting) -> JobOut:
    return JobOut(
        id=job.id,
        user_id=job.user_id,
        file_id=job.file_id,
        source_type=job.source_type,
        source_pages=job.source_pages,
        item_index=job.item_index,
        status=job.status,
        title=job.title,
        employer=job.employer,
        location=job.location,
        contract_type=job.contract_type,
        min_degree=job.min_degree,
        min_experience_years=float(job.min_experience_years) if job.min_experience_years is not None else None,
        languages_required=list(job.languages_required or []),
        missions=list(job.missions or []),
        requirements=list(job.requirements or []),
        skills=[link.skill.name for link in job.skills if link.skill is not None],
        deadline=job.deadline,
        contact=Contact.model_validate(job.contact or {}),
        apply_instructions=job.apply_instructions,
        raw_text=job.raw_text,
        confidence=float(job.confidence) if job.confidence is not None else None,
        model_version=job.model_version,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.post(
    "/jobs/upload",
    response_model=UploadAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(enforce_rate_limit)],
)
def upload_job_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UploadAcceptedResponse:
    """Reçoit une image ou un PDF d'offre, déduplique par SHA-256 et lance l'extraction asynchrone."""
    raw_bytes, mime_type, sha256 = validate_and_read_upload(file)

    existing_file = db.scalar(
        select(FileRecord).where(FileRecord.user_id == current_user.id, FileRecord.sha256 == sha256)
    )
    if existing_file is not None and existing_file.processing_status != "failed":
        existing_job = db.scalar(
            select(JobPosting)
            .where(JobPosting.file_id == existing_file.id, JobPosting.user_id == current_user.id)
            .order_by(JobPosting.item_index.asc())
        )
        if existing_job is not None:
            return UploadAcceptedResponse(
                file_id=existing_file.id,
                job_id=existing_job.id,
                status=existing_job.status,
                mime_type=existing_file.mime_type,
                deduplicated=True,
            )

    enforce_and_record_quota(db, current_user, "extraction")

    stored = save_bytes_to_storage(current_user.id, raw_bytes, mime_type, sha256)
    if existing_file is None:
        file_rec = FileRecord(
            user_id=current_user.id,
            kind="job_image",
            storage_path=stored.storage_path,
            mime_type=stored.mime_type,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            processing_status="pending",
        )
        db.add(file_rec)
        db.flush()
    else:
        file_rec = existing_file
        delete_stored_file(file_rec.storage_path)
        file_rec.storage_path = stored.storage_path
        file_rec.processing_status = "pending"
        file_rec.error_message = None

    initial_source = "pdf_scanned" if mime_type == "application/pdf" else "image"
    job = JobPosting(
        user_id=current_user.id,
        file_id=file_rec.id,
        source_type=initial_source,
        item_index=0,
        status="pending",
    )
    db.add(job)
    db.commit()

    background_tasks.add_task(enqueue_file_extraction, file_rec.id, job.id)
    return UploadAcceptedResponse(
        file_id=file_rec.id,
        job_id=job.id,
        status=job.status,
        mime_type=file_rec.mime_type,
        deduplicated=False,
    )


@router.post(
    "/jobs/text",
    response_model=JobSummary,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(enforce_rate_limit)],
)
def submit_job_text(
    payload: JobTextCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobSummary:
    """Soumet une offre en texte brut (saute le VLM) et lance sa structuration."""
    enforce_and_record_quota(db, current_user, "extraction")
    job = JobPosting(
        user_id=current_user.id,
        file_id=None,
        source_type="text",
        item_index=0,
        status="pending",
        raw_text=payload.raw_text,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(enqueue_text_extraction, job.id, payload.raw_text)
    return _serialize_job_summary(job)


@router.get("/jobs", response_model=list[JobSummary])
def list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    deadline_before: date | None = Query(default=None),
    q: str | None = Query(default=None, min_length=1, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobSummary]:
    """Liste les offres d'emploi de l'utilisateur avec filtres statut, date limite et recherche."""
    stmt = select(JobPosting).where(JobPosting.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(JobPosting.status == status_filter)
    if deadline_before:
        stmt = stmt.where(JobPosting.deadline.is_not(None), JobPosting.deadline <= deadline_before)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                JobPosting.title.ilike(pattern),
                JobPosting.employer.ilike(pattern),
                JobPosting.location.ilike(pattern),
                JobPosting.raw_text.ilike(pattern),
            )
        )
    jobs = db.scalars(stmt.order_by(JobPosting.created_at.desc())).all()
    return [_serialize_job_summary(j) for j in jobs]


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    """Retourne le statut et les champs extraits d'une offre."""
    job = db.scalar(
        select(JobPosting).where(JobPosting.id == job_id, JobPosting.user_id == current_user.id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
    return _serialize_job_out(job)


@router.patch("/jobs/{job_id}", response_model=JobOut)
def patch_job(
    job_id: uuid.UUID,
    payload: JobUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    """Permet de corriger l'extraction et journalise chaque écart dans extraction_corrections."""
    job = db.scalar(
        select(JobPosting).where(JobPosting.id == job_id, JobPosting.user_id == current_user.id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")

    updates = payload.model_dump(exclude_unset=True)
    for field, new_val in updates.items():
        if field == "skills":
            old_skills = [link.skill.name for link in job.skills if link.skill is not None]
            if old_skills != (new_val or []):
                db.add(
                    ExtractionCorrection(
                        job_posting_id=job.id,
                        field="skills",
                        model_value=old_skills,
                        corrected_value=new_val,
                    )
                )
            clients = ModelClients()
            for link in list(job.skills):
                db.delete(link)
            db.flush()
            seen_ids: set[int] = set()
            for skill_name in new_val or []:
                skill = get_or_create_skill(db, skill_name, clients)
                if skill and skill.id not in seen_ids:
                    seen_ids.add(skill.id)
                    db.add(JobPostingSkill(job_posting_id=job.id, skill_id=skill.id, required=True))
            continue

        old_val = getattr(job, field)
        if field == "deadline" and new_val is not None:
            old_cmp = old_val.isoformat() if old_val else None
            new_cmp = new_val.isoformat()
        elif field == "min_experience_years":
            old_cmp = float(old_val) if old_val is not None else None
            new_cmp = new_val
        else:
            old_cmp = old_val
            new_cmp = new_val

        if old_cmp != new_cmp and field != "status":
            db.add(
                ExtractionCorrection(
                    job_posting_id=job.id,
                    field=field,
                    model_value=old_cmp,
                    corrected_value=new_cmp,
                )
            )
        setattr(job, field, new_val)

    if "status" not in updates and job.status == "needs_review":
        job.status = "extracted"

    db.commit()
    db.refresh(job)
    return _serialize_job_out(job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Supprime une offre et le fichier physique si aucune autre offre ne le référence."""
    job = db.scalar(
        select(JobPosting).where(JobPosting.id == job_id, JobPosting.user_id == current_user.id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")

    file_rec = job.file
    db.delete(job)
    db.flush()

    if file_rec is not None:
        remaining = db.scalar(select(JobPosting.id).where(JobPosting.file_id == file_rec.id))
        if remaining is None:
            delete_stored_file(file_rec.storage_path)
            db.delete(file_rec)

    db.commit()


@router.get("/files/{file_id}", response_model=FileStatusResponse)
def get_file_status(
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileStatusResponse:
    """Retourne le statut d'un fichier uploadé ainsi que les offres détectées."""
    file_rec = db.scalar(
        select(FileRecord).where(FileRecord.id == file_id, FileRecord.user_id == current_user.id)
    )
    if file_rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier introuvable.")

    jobs = db.scalars(
        select(JobPosting)
        .where(JobPosting.file_id == file_rec.id, JobPosting.user_id == current_user.id)
        .order_by(JobPosting.item_index.asc())
    ).all()
    return FileStatusResponse(
        file_id=file_rec.id,
        kind=file_rec.kind,
        mime_type=file_rec.mime_type,
        size_bytes=file_rec.size_bytes,
        page_count=file_rec.page_count,
        pdf_kind=file_rec.pdf_kind,
        status=file_rec.processing_status,
        error_message=file_rec.error_message,
        created_at=file_rec.created_at,
        jobs=[_serialize_job_summary(j) for j in jobs],
    )


@router.get("/files/{file_id}/jobs", response_model=list[JobSummary])
def get_file_jobs(
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobSummary]:
    """Retourne toutes les offres extraites depuis un fichier donné."""
    file_rec = db.scalar(
        select(FileRecord).where(FileRecord.id == file_id, FileRecord.user_id == current_user.id)
    )
    if file_rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier introuvable.")

    jobs = db.scalars(
        select(JobPosting)
        .where(JobPosting.file_id == file_rec.id, JobPosting.user_id == current_user.id)
        .order_by(JobPosting.item_index.asc())
    ).all()
    return [_serialize_job_summary(j) for j in jobs]


@router.get("/files/{file_id}/content")
def download_file_content(
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    """Sert un fichier uniquement au propriétaire authentifié (pour aperçu côte-à-côte)."""
    file_rec = db.scalar(
        select(FileRecord).where(FileRecord.id == file_id, FileRecord.user_id == current_user.id)
    )
    if file_rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier introuvable.")

    path = resolve_storage_path(file_rec.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier physique manquant.")
    return FileResponse(path=path, media_type=file_rec.mime_type)
