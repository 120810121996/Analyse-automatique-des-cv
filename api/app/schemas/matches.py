"""Schémas Pydantic pour le matching, les lettres de motivation et les documents générés."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HardCheck(BaseModel):
    """Contrôle déterministe sur un critère éliminatoire."""

    criterion: str
    required: str
    have: str
    ok: bool


class SkillMatch(BaseModel):
    """Compétence satisfaite avec preuve tirée du profil candidat."""

    skill: str
    evidence: str


class MatchOut(BaseModel):
    """Résultat complet d'un matching offre / profil."""

    id: uuid.UUID
    job_posting_id: uuid.UUID
    profile_version: int
    status: Literal["pending", "done", "failed"]
    verdict: Literal["bon", "partiel", "faible"] | None = None
    score: int | None = Field(default=None, ge=0, le=100)
    hard_checks: list[HardCheck] = Field(default_factory=list)
    skills_matched: list[SkillMatch] = Field(default_factory=list)
    skills_missing: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    advice: list[str] = Field(default_factory=list)
    llm_model: str | None = None
    error_message: str | None = None
    created_at: datetime


class MatchLLMAnalysis(BaseModel):
    """Sortie structurée exigée du LLM texte lors de la phase d'analyse."""

    skills_matched: list[SkillMatch] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    advice: list[str] = Field(default_factory=list)


class CoverLetterRequest(BaseModel):
    """Paramètres optionnels pour générer une lettre ou des conseils CV."""

    tone: Literal["formel", "dynamique", "sobre"] = "formel"
    include_cv_tips: bool = True


class GeneratedDocumentOut(BaseModel):
    """Document généré (lettre de motivation ou conseils d'adaptation CV)."""

    id: uuid.UUID
    job_posting_id: uuid.UUID
    kind: Literal["cover_letter", "cv_tips"]
    content: str
    created_at: datetime
