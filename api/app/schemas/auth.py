"""Schémas d'authentification et compte utilisateur."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    """Inscription avec consentement obligatoire au traitement des données."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=40)
    language: Literal["fr", "en"] = "fr"
    consent: bool = Field(..., description="Doit être true pour créer le compte")


class LoginRequest(BaseModel):
    """Identifiants de connexion."""

    email: str
    password: str


class RefreshRequest(BaseModel):
    """Demande de renouvellement de jeton."""

    refresh_token: str


class TokenResponse(BaseModel):
    """Paire JWT access + refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserMeResponse(BaseModel):
    """Informations du compte courant et quota journalier restant."""

    id: uuid.UUID
    email: str
    full_name: str | None
    phone: str | None
    language: str
    plan: str
    consent_at: datetime
    created_at: datetime
    remaining_daily_quota: int | None
