"""Routes de gestion du profil candidat, expériences, formations, compétences et import CV."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_and_record_quota, get_current_user
from app.core.storage import resolve_storage_path, save_bytes_to_storage, validate_and_read_upload
from app.models.entities import (
    FileRecord,
    Profile,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    User,
)
from app.schemas.profile import (
    CVImportDraft,
    CVImportResponse,
    EducationIn,
    EducationOut,
    ExperienceIn,
    ExperienceOut,
    LanguageItem,
    ProfileOut,
    ProfileUpdate,
    SkillItem,
    SkillsReplaceRequest,
)
from app.services.extraction import get_or_create_skill
from app.services.model_clients import ModelClients
from app.services.pdf_router import analyze_pdf
from app.services.profile_parser import parse_cv_file

router = APIRouter(prefix="/profile", tags=["profile"])


def _get_or_create_profile(db: Session, user: User) -> Profile:
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    if profile is None:
        profile = Profile(user_id=user.id, languages=[], mobility=False, version=1)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _refresh_profile_embedding(profile: Profile) -> None:
    clients = ModelClients()
    parts = [
        profile.headline,
        profile.summary,
        profile.highest_degree,
        " ".join(ps.skill.name for ps in profile.skills if ps.skill),
        " ".join(e.title for e in profile.experiences),
    ]
    text = " ".join(p for p in parts if p)
    if text.strip():
        profile.embedding = clients.embed_texts([text])[0]


def _serialize_profile(profile: Profile) -> ProfileOut:
    return ProfileOut(
        id=profile.id,
        user_id=profile.user_id,
        headline=profile.headline,
        summary=profile.summary,
        city=profile.city,
        region=profile.region,
        years_experience=float(profile.years_experience) if profile.years_experience is not None else None,
        highest_degree=profile.highest_degree,
        languages=[LanguageItem.model_validate(item) for item in (profile.languages or [])],
        mobility=profile.mobility,
        salary_expectation=profile.salary_expectation,
        version=profile.version,
        updated_at=profile.updated_at,
        experiences=[ExperienceOut.model_validate(e) for e in profile.experiences],
        education=[EducationOut.model_validate(ed) for ed in profile.education],
        skills=[
            SkillItem(name=ps.skill.name, level=ps.level)
            for ps in profile.skills
            if ps.skill is not None
        ],
    )


def _apply_cv_draft(db: Session, profile: Profile, draft: CVImportDraft) -> None:
    if draft.headline:
        profile.headline = draft.headline
    if draft.summary:
        profile.summary = draft.summary
    if draft.city:
        profile.city = draft.city
    if draft.region:
        profile.region = draft.region
    if draft.years_experience is not None:
        profile.years_experience = Decimal(str(draft.years_experience))
    if draft.highest_degree:
        profile.highest_degree = draft.highest_degree
    if draft.languages:
        profile.languages = [lang.model_dump() for lang in draft.languages]

    clients = ModelClients()
    if draft.skills:
        for link in list(profile.skills):
            db.delete(link)
        db.flush()
        seen: set[int] = set()
        for sk in draft.skills:
            skill_obj = get_or_create_skill(db, sk.name, clients)
            if skill_obj and skill_obj.id not in seen:
                seen.add(skill_obj.id)
                db.add(ProfileSkill(profile_id=profile.id, skill_id=skill_obj.id, level=sk.level))

    if draft.experiences:
        for exp in list(profile.experiences):
            db.delete(exp)
        db.flush()
        for exp_in in draft.experiences:
            db.add(ProfileExperience(profile_id=profile.id, **exp_in.model_dump()))

    if draft.education:
        for edu in list(profile.education):
            db.delete(edu)
        db.flush()
        for edu_in in draft.education:
            db.add(ProfileEducation(profile_id=profile.id, **edu_in.model_dump()))

    profile.version += 1
    db.flush()
    _refresh_profile_embedding(profile)


@router.get("", response_model=ProfileOut)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    """Retourne le profil complet du candidat connecté."""
    profile = _get_or_create_profile(db, current_user)
    return _serialize_profile(profile)


@router.put("", response_model=ProfileOut)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    """Met à jour les champs principaux du profil et incrémente sa version."""
    profile = _get_or_create_profile(db, current_user)
    profile.headline = payload.headline
    profile.summary = payload.summary
    profile.city = payload.city
    profile.region = payload.region
    profile.years_experience = (
        Decimal(str(payload.years_experience)) if payload.years_experience is not None else None
    )
    profile.highest_degree = payload.highest_degree
    profile.languages = [lang.model_dump() for lang in payload.languages]
    profile.mobility = payload.mobility
    profile.salary_expectation = payload.salary_expectation
    profile.version += 1
    _refresh_profile_embedding(profile)
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


@router.post("/import-cv", response_model=CVImportResponse)
def import_cv(
    file: UploadFile = File(...),
    apply: bool = Query(default=False, description="Si true, applique immédiatement le brouillon au profil"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CVImportResponse:
    """Importe un CV (PDF texte/scanné ou image) et retourne un profil pré-rempli à valider."""
    raw_bytes, mime_type, sha256 = validate_and_read_upload(file)
    enforce_and_record_quota(db, current_user, "cv_import")

    existing_file = db.scalar(
        select(FileRecord).where(FileRecord.user_id == current_user.id, FileRecord.sha256 == sha256)
    )
    if existing_file is not None:
        file_rec = existing_file
    else:
        stored = save_bytes_to_storage(current_user.id, raw_bytes, mime_type, sha256)
        file_rec = FileRecord(
            user_id=current_user.id,
            kind="cv",
            storage_path=stored.storage_path,
            mime_type=stored.mime_type,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            processing_status="processing",
        )
        db.add(file_rec)
        db.flush()

    disk_path = resolve_storage_path(file_rec.storage_path)
    try:
        if mime_type == "application/pdf":
            info = analyze_pdf(str(disk_path))
            file_rec.page_count = info["page_count"]
            file_rec.pdf_kind = info["kind"]
        draft = parse_cv_file(disk_path, mime_type)
        file_rec.processing_status = "done"
        file_rec.error_message = None
    except ValueError as exc:
        file_rec.processing_status = "failed"
        file_rec.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    profile_out = None
    if apply:
        profile = _get_or_create_profile(db, current_user)
        _apply_cv_draft(db, profile, draft)
        db.commit()
        db.refresh(profile)
        profile_out = _serialize_profile(profile)
    else:
        db.commit()

    return CVImportResponse(file_id=file_rec.id, applied=apply, draft=draft, profile=profile_out)


@router.post("/experiences", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
def add_experience(
    payload: ExperienceIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExperienceOut:
    """Ajoute une expérience professionnelle et incrémente la version du profil."""
    profile = _get_or_create_profile(db, current_user)
    exp = ProfileExperience(profile_id=profile.id, **payload.model_dump())
    db.add(exp)
    profile.version += 1
    db.flush()
    _refresh_profile_embedding(profile)
    db.commit()
    db.refresh(exp)
    return ExperienceOut.model_validate(exp)


@router.put("/experiences/{exp_id}", response_model=ExperienceOut)
def update_experience(
    exp_id: uuid.UUID,
    payload: ExperienceIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExperienceOut:
    """Met à jour une expérience existante du candidat."""
    profile = _get_or_create_profile(db, current_user)
    exp = db.scalar(
        select(ProfileExperience).where(
            ProfileExperience.id == exp_id,
            ProfileExperience.profile_id == profile.id,
        )
    )
    if exp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expérience introuvable.")
    for field, val in payload.model_dump().items():
        setattr(exp, field, val)
    profile.version += 1
    _refresh_profile_embedding(profile)
    db.commit()
    db.refresh(exp)
    return ExperienceOut.model_validate(exp)


@router.delete("/experiences/{exp_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(
    exp_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Supprime une expérience du profil."""
    profile = _get_or_create_profile(db, current_user)
    exp = db.scalar(
        select(ProfileExperience).where(
            ProfileExperience.id == exp_id,
            ProfileExperience.profile_id == profile.id,
        )
    )
    if exp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expérience introuvable.")
    db.delete(exp)
    profile.version += 1
    db.flush()
    _refresh_profile_embedding(profile)
    db.commit()


@router.post("/education", response_model=EducationOut, status_code=status.HTTP_201_CREATED)
def add_education(
    payload: EducationIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EducationOut:
    """Ajoute une formation / un diplôme au profil."""
    profile = _get_or_create_profile(db, current_user)
    edu = ProfileEducation(profile_id=profile.id, **payload.model_dump())
    db.add(edu)
    profile.version += 1
    db.commit()
    db.refresh(edu)
    return EducationOut.model_validate(edu)


@router.put("/education/{edu_id}", response_model=EducationOut)
def update_education(
    edu_id: uuid.UUID,
    payload: EducationIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EducationOut:
    """Met à jour une formation existante."""
    profile = _get_or_create_profile(db, current_user)
    edu = db.scalar(
        select(ProfileEducation).where(
            ProfileEducation.id == edu_id,
            ProfileEducation.profile_id == profile.id,
        )
    )
    if edu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Formation introuvable.")
    for field, val in payload.model_dump().items():
        setattr(edu, field, val)
    profile.version += 1
    db.commit()
    db.refresh(edu)
    return EducationOut.model_validate(edu)


@router.delete("/education/{edu_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_education(
    edu_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Supprime une formation du profil."""
    profile = _get_or_create_profile(db, current_user)
    edu = db.scalar(
        select(ProfileEducation).where(
            ProfileEducation.id == edu_id,
            ProfileEducation.profile_id == profile.id,
        )
    )
    if edu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Formation introuvable.")
    db.delete(edu)
    profile.version += 1
    db.commit()


@router.put("/skills", response_model=list[SkillItem])
def replace_skills(
    payload: SkillsReplaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SkillItem]:
    """Remplace l'ensemble des compétences déclarées du candidat."""
    profile = _get_or_create_profile(db, current_user)
    clients = ModelClients()

    for link in list(profile.skills):
        db.delete(link)
    db.flush()

    seen: set[int] = set()
    result: list[SkillItem] = []
    for item in payload.skills:
        skill = get_or_create_skill(db, item.name, clients)
        if skill and skill.id not in seen:
            seen.add(skill.id)
            db.add(ProfileSkill(profile_id=profile.id, skill_id=skill.id, level=item.level))
            result.append(SkillItem(name=skill.name, level=item.level))

    profile.version += 1
    db.flush()
    _refresh_profile_embedding(profile)
    db.commit()
    return result
