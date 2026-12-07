"""Routes de matching offre / profil et génération de documents."""

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_and_record_quota, get_current_user
from app.models.entities import GeneratedDocument, JobPosting, Match, Profile, User
from app.schemas.matches import (
    CoverLetterRequest,
    GeneratedDocumentOut,
    HardCheck,
    MatchOut,
    SkillMatch,
)
from app.services.letters import generate_cover_letter_and_tips
from app.workers.tasks import enqueue_matching

router = APIRouter(tags=["matches"])


def _serialize_match(match: Match) -> MatchOut:
    return MatchOut(
        id=match.id,
        job_posting_id=match.job_posting_id,
        profile_version=match.profile_version,
        status=match.status,
        verdict=match.verdict,
        score=match.score,
        hard_checks=[HardCheck.model_validate(item) for item in (match.hard_checks or [])],
        skills_matched=[SkillMatch.model_validate(item) for item in (match.skills_matched or [])],
        skills_missing=list(match.skills_missing or []),
        strengths=list(match.strengths or []),
        gaps=list(match.gaps or []),
        advice=list(match.advice or []),
        llm_model=match.llm_model,
        error_message=match.error_message,
        created_at=match.created_at,
    )


def _get_owned_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> JobPosting:
    job = db.scalar(select(JobPosting).where(JobPosting.id == job_id, JobPosting.user_id == user_id))
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")
    return job


@router.post("/jobs/{job_id}/match", response_model=MatchOut, status_code=status.HTTP_202_ACCEPTED)
def trigger_match(
    job_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    force: bool = Query(default=False, description="Recalculer même si cette version de profil a déjà un match"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchOut:
    """Lance l'analyse offre / profil (idempotente par version de profil)."""
    job = _get_owned_job(db, current_user.id, job_id)
    if job.status not in {"extracted", "needs_review"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"L'offre n'est pas encore prête pour le matching (statut : {job.status}).",
        )

    profile = db.scalar(select(Profile).where(Profile.user_id == current_user.id))
    if profile is None:
        profile = Profile(user_id=current_user.id, languages=[], mobility=False, version=1)
        db.add(profile)
        db.flush()

    existing = db.scalar(
        select(Match).where(
            Match.user_id == current_user.id,
            Match.job_posting_id == job.id,
            Match.profile_version == profile.version,
        )
    )
    if existing is not None:
        if not force and existing.status in {"pending", "done"}:
            return _serialize_match(existing)
        existing.status = "pending"
        existing.error_message = None
        match = existing
    else:
        match = Match(
            user_id=current_user.id,
            job_posting_id=job.id,
            profile_version=profile.version,
            status="pending",
        )
        db.add(match)

    enforce_and_record_quota(db, current_user, "match")
    db.commit()
    db.refresh(match)

    background_tasks.add_task(enqueue_matching, match.id)
    return _serialize_match(match)


@router.get("/jobs/{job_id}/match", response_model=MatchOut)
def get_latest_match(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MatchOut:
    """Retourne le dernier résultat de matching pour une offre donnée."""
    _get_owned_job(db, current_user.id, job_id)
    match = db.scalar(
        select(Match)
        .where(Match.user_id == current_user.id, Match.job_posting_id == job_id)
        .order_by(Match.profile_version.desc(), Match.created_at.desc())
    )
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aucun matching trouvé pour cette offre.")
    return _serialize_match(match)


@router.post("/jobs/{job_id}/cover-letter", response_model=list[GeneratedDocumentOut])
def create_cover_letter(
    job_id: uuid.UUID,
    tone: str = Query(default="formel", pattern="^(formel|dynamique|sobre)$"),
    payload: CoverLetterRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GeneratedDocumentOut]:
    """Génère une lettre de motivation (et des conseils CV) pour cette offre."""
    job = _get_owned_job(db, current_user.id, job_id)
    profile = db.scalar(select(Profile).where(Profile.user_id == current_user.id))
    if profile is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Veuillez d'abord renseigner votre profil.")

    enforce_and_record_quota(db, current_user, "letter")
    effective_tone = payload.tone if payload else tone
    include_tips = payload.include_cv_tips if payload else True

    latest_match = db.scalar(
        select(Match)
        .where(Match.user_id == current_user.id, Match.job_posting_id == job.id, Match.status == "done")
        .order_by(Match.profile_version.desc())
    )

    letter_text, tips_text = generate_cover_letter_and_tips(
        current_user, profile, job, latest_match, tone=effective_tone
    )

    created: list[GeneratedDocument] = []
    letter_doc = GeneratedDocument(
        user_id=current_user.id,
        job_posting_id=job.id,
        kind="cover_letter",
        content=letter_text,
    )
    db.add(letter_doc)
    created.append(letter_doc)

    if include_tips:
        tips_doc = GeneratedDocument(
            user_id=current_user.id,
            job_posting_id=job.id,
            kind="cv_tips",
            content=tips_text,
        )
        db.add(tips_doc)
        created.append(tips_doc)

    db.commit()
    for doc in created:
        db.refresh(doc)

    return [
        GeneratedDocumentOut(
            id=d.id,
            job_posting_id=d.job_posting_id,
            kind=d.kind,
            content=d.content,
            created_at=d.created_at,
        )
        for d in created
    ]


@router.get("/jobs/{job_id}/documents", response_model=list[GeneratedDocumentOut])
def list_job_documents(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GeneratedDocumentOut]:
    """Liste les lettres de motivation et conseils CV générés pour cette offre."""
    _get_owned_job(db, current_user.id, job_id)
    docs = db.scalars(
        select(GeneratedDocument)
        .where(GeneratedDocument.user_id == current_user.id, GeneratedDocument.job_posting_id == job_id)
        .order_by(GeneratedDocument.created_at.desc())
    ).all()
    return [
        GeneratedDocumentOut(
            id=d.id,
            job_posting_id=d.job_posting_id,
            kind=d.kind,
            content=d.content,
            created_at=d.created_at,
        )
        for d in docs
    ]
