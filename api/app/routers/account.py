"""Routes de gestion des données personnelles (export, suppression) et santé du service."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.storage import delete_stored_file
from app.models.entities import User

router = APIRouter(tags=["account"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Vérifie la disponibilité de l'API et de la base de données."""
    settings = get_settings()
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "model_provider": settings.MODEL_PROVIDER,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/account/export")
def export_account_data(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Exporte toutes les données personnelles de l'utilisateur au format JSON."""
    profile = current_user.profile
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": {
            "id": str(current_user.id),
            "email": current_user.email,
            "full_name": current_user.full_name,
            "phone": current_user.phone,
            "language": current_user.language,
            "plan": current_user.plan,
            "consent_at": current_user.consent_at.isoformat(),
            "created_at": current_user.created_at.isoformat(),
        },
        "profile": {
            "headline": profile.headline,
            "summary": profile.summary,
            "city": profile.city,
            "region": profile.region,
            "years_experience": float(profile.years_experience) if profile.years_experience is not None else None,
            "highest_degree": profile.highest_degree,
            "languages": profile.languages,
            "mobility": profile.mobility,
            "salary_expectation": profile.salary_expectation,
            "version": profile.version,
            "experiences": [
                {
                    "title": e.title,
                    "company": e.company,
                    "start_date": e.start_date.isoformat() if e.start_date else None,
                    "end_date": e.end_date.isoformat() if e.end_date else None,
                    "description": e.description,
                }
                for e in profile.experiences
            ],
            "education": [
                {
                    "degree": ed.degree,
                    "field": ed.field,
                    "school": ed.school,
                    "year": ed.year,
                }
                for ed in profile.education
            ],
            "skills": [
                {"name": ps.skill.name, "level": ps.level}
                for ps in profile.skills
                if ps.skill is not None
            ],
        }
        if profile
        else None,
        "jobs": [
            {
                "id": str(j.id),
                "title": j.title,
                "employer": j.employer,
                "location": j.location,
                "status": j.status,
                "source_type": j.source_type,
                "deadline": j.deadline.isoformat() if j.deadline else None,
                "created_at": j.created_at.isoformat(),
            }
            for j in current_user.job_postings
        ],
        "matches": [
            {
                "id": str(m.id),
                "job_posting_id": str(m.job_posting_id),
                "profile_version": m.profile_version,
                "verdict": m.verdict,
                "score": m.score,
                "created_at": m.created_at.isoformat(),
            }
            for m in current_user.matches
        ],
        "applications": [
            {
                "id": str(a.id),
                "job_posting_id": str(a.job_posting_id),
                "status": a.status,
                "applied_at": a.applied_at.isoformat() if a.applied_at else None,
                "notes": a.notes,
            }
            for a in current_user.applications
        ],
    }


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Supprime définitivement le compte, ses fichiers physiques et toutes les données liées."""
    for file_rec in list(current_user.files):
        delete_stored_file(file_rec.storage_path)

    db.delete(current_user)
    db.commit()
