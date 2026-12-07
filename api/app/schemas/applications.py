"""Schémas Pydantic pour le suivi des candidatures et échéances."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

ApplicationStatus = Literal["to_apply", "applied", "interview", "offer", "rejected", "abandoned"]


class ApplicationCreate(BaseModel):
    """Ajout d'une offre au suivi de candidatures."""

    job_posting_id: uuid.UUID
    status: ApplicationStatus = "to_apply"
    applied_at: date | None = None
    notes: str | None = Field(default=None, max_length=3000)


class ApplicationUpdate(BaseModel):
    """Mise à jour du statut ou des notes d'une candidature."""

    status: ApplicationStatus | None = None
    applied_at: date | None = None
    notes: str | None = Field(default=None, max_length=3000)


class ApplicationOut(BaseModel):
    """Vue détaillée d'une candidature avec informations clés de l'offre associée."""

    id: uuid.UUID
    user_id: uuid.UUID
    job_posting_id: uuid.UUID
    status: ApplicationStatus
    applied_at: date | None
    notes: str | None
    updated_at: datetime
    job_title: str | None = None
    employer: str | None = None
    location: str | None = None
    deadline: date | None = None
