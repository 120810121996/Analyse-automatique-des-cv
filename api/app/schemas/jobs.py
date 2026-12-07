"""Schémas Pydantic pour l'extraction VLM/PDF et la gestion des offres d'emploi."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Contact(BaseModel):
    """Coordonnées extraites d'une offre d'emploi."""

    email: str | None = None
    phone: str | None = None
    address: str | None = None


class JobExtraction(BaseModel):
    """Schéma strict validant la sortie d'extraction du VLM ou du LLM texte."""

    title: str | None = None
    employer: str | None = None
    location: str | None = None
    contract_type: Literal["CDI", "CDD", "stage", "freelance", "concours", "autre"] | None = None
    min_degree: str | None = None
    min_experience_years: float | None = Field(default=None, ge=0, le=40)
    languages_required: list[str] = Field(default_factory=list)
    missions: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    deadline: date | None = None
    contact: Contact = Field(default_factory=Contact)
    apply_instructions: str | None = None
    raw_text: str = ""
    confidence: float = Field(default=0.7, ge=0, le=1)
    source_pages: list[int] | None = None


class MultiJobExtraction(BaseModel):
    """Liste d'offres extraites depuis un fichier multi-annonces (journal, concours)."""

    postings: list[JobExtraction] = Field(default_factory=list)


class JobTextCreate(BaseModel):
    """Soumission directe d'une offre en texte brut (sans VLM)."""

    raw_text: str = Field(..., min_length=20, max_length=25000)


class JobUpdate(BaseModel):
    """Correction manuelle d'une offre par l'utilisateur (journalisée dans extraction_corrections)."""

    title: str | None = None
    employer: str | None = None
    location: str | None = None
    contract_type: Literal["CDI", "CDD", "stage", "freelance", "concours", "autre"] | None = None
    min_degree: str | None = None
    min_experience_years: float | None = Field(default=None, ge=0, le=40)
    languages_required: list[str] | None = None
    missions: list[str] | None = None
    requirements: list[str] | None = None
    skills: list[str] | None = None
    deadline: date | None = None
    contact: Contact | None = None
    apply_instructions: str | None = None
    status: Literal["extracted", "needs_review"] | None = None


class JobSummary(BaseModel):
    """Résumé léger d'une offre (pour listes et réponses multi-offres)."""

    id: uuid.UUID
    job_id: uuid.UUID
    file_id: uuid.UUID | None
    source_type: str
    source_pages: list[int] | None
    item_index: int
    status: str
    title: str | None
    employer: str | None
    location: str | None
    contract_type: str | None
    deadline: date | None
    confidence: float | None
    created_at: datetime


class JobOut(BaseModel):
    """Représentation complète d'une offre d'emploi."""

    model_config = ConfigDict(protected_namespaces=())

    id: uuid.UUID
    user_id: uuid.UUID
    file_id: uuid.UUID | None
    source_type: str
    source_pages: list[int] | None
    item_index: int
    status: str
    title: str | None
    employer: str | None
    location: str | None
    contract_type: str | None
    min_degree: str | None
    min_experience_years: float | None
    languages_required: list[str]
    missions: list[str]
    requirements: list[str]
    skills: list[str]
    deadline: date | None
    contact: Contact
    apply_instructions: str | None
    raw_text: str | None
    confidence: float | None
    model_version: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class UploadAcceptedResponse(BaseModel):
    """Réponse HTTP 202 lors de l'upload d'une image ou d'un PDF."""

    file_id: uuid.UUID
    job_id: uuid.UUID
    status: str
    mime_type: str
    deduplicated: bool = False


class FileStatusResponse(BaseModel):
    """Statut d'un fichier uploadé et offres détectées à l'intérieur."""

    file_id: uuid.UUID
    kind: str
    mime_type: str
    size_bytes: int
    page_count: int | None
    pdf_kind: str | None
    status: str
    error_message: str | None
    created_at: datetime
    jobs: list[JobSummary] = Field(default_factory=list)
