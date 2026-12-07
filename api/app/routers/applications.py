"""Routes de suivi des candidatures et alertes d'échéances."""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import Application, JobPosting, User
from app.schemas.applications import ApplicationCreate, ApplicationOut, ApplicationUpdate

router = APIRouter(prefix="/applications", tags=["applications"])


def _serialize_application(app: Application) -> ApplicationOut:
    job = app.job_posting
    return ApplicationOut(
        id=app.id,
        user_id=app.user_id,
        job_posting_id=app.job_posting_id,
        status=app.status,
        applied_at=app.applied_at,
        notes=app.notes,
        updated_at=app.updated_at,
        job_title=job.title if job else None,
        employer=job.employer if job else None,
        location=job.location if job else None,
        deadline=job.deadline if job else None,
    )


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    """Ajoute une offre au tableau de suivi des candidatures."""
    job = db.scalar(
        select(JobPosting).where(
            JobPosting.id == payload.job_posting_id,
            JobPosting.user_id == current_user.id,
        )
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Offre introuvable.")

    existing = db.scalar(
        select(Application).where(
            Application.user_id == current_user.id,
            Application.job_posting_id == job.id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cette offre est déjà suivie.")

    application = Application(
        user_id=current_user.id,
        job_posting_id=job.id,
        status=payload.status,
        applied_at=payload.applied_at,
        notes=payload.notes,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return _serialize_application(application)


@router.patch("/{application_id}", response_model=ApplicationOut)
def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationOut:
    """Met à jour le statut, la date d'envoi ou les notes d'une candidature."""
    application = db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
    )
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidature introuvable.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(application, field, value)

    if updates.get("status") == "applied" and application.applied_at is None:
        application.applied_at = date.today()

    db.commit()
    db.refresh(application)
    return _serialize_application(application)


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApplicationOut]:
    """Retourne le tableau de suivi des candidatures."""
    stmt = select(Application).where(Application.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(Application.status == status_filter)
    apps = db.scalars(stmt.order_by(Application.updated_at.desc())).all()
    return [_serialize_application(a) for a in apps]


@router.get("/deadlines", response_model=list[ApplicationOut])
def list_upcoming_deadlines(
    days: int = Query(default=14, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApplicationOut]:
    """Liste les candidatures actives dont la date limite approche."""
    today = date.today()
    limit_date = today + timedelta(days=days)
    apps = db.scalars(
        select(Application)
        .join(JobPosting, Application.job_posting_id == JobPosting.id)
        .where(
            Application.user_id == current_user.id,
            Application.status.in_(["to_apply", "applied", "interview"]),
            JobPosting.deadline.is_not(None),
            JobPosting.deadline >= today,
            JobPosting.deadline <= limit_date,
        )
        .order_by(JobPosting.deadline.asc())
    ).all()
    return [_serialize_application(a) for a in apps]
