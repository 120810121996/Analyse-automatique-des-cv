"""Schémas du profil candidat, expériences, formations et compétences."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LanguageItem(BaseModel):
    """Langue maîtrisée avec niveau CECR optionnel."""

    lang: str = Field(..., min_length=2, max_length=30)
    level: str | None = Field(default=None, max_length=20)


class SkillItem(BaseModel):
    """Compétence du candidat avec niveau optionnel."""

    name: str = Field(..., min_length=1, max_length=100)
    level: Literal["debutant", "intermediaire", "avance"] | None = None


class ExperienceIn(BaseModel):
    """Création ou mise à jour d'une expérience professionnelle."""

    title: str = Field(..., min_length=1, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = None


class ExperienceOut(ExperienceIn):
    """Représentation retournée d'une expérience."""

    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class EducationIn(BaseModel):
    """Création ou mise à jour d'un diplôme / formation."""

    degree: str = Field(..., min_length=1, max_length=150)
    field: str | None = Field(default=None, max_length=150)
    school: str | None = Field(default=None, max_length=200)
    year: int | None = Field(default=None, ge=1950, le=2050)


class EducationOut(EducationIn):
    """Représentation retournée d'une formation."""

    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class ProfileUpdate(BaseModel):
    """Mise à jour du profil principal (incrémente version)."""

    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    years_experience: float | None = Field(default=None, ge=0, le=60)
    highest_degree: str | None = Field(default=None, max_length=80)
    languages: list[LanguageItem] = Field(default_factory=list)
    mobility: bool = False
    salary_expectation: int | None = Field(default=None, ge=0)


class SkillsReplaceRequest(BaseModel):
    """Remplacement atomique des compétences du profil."""

    skills: list[SkillItem] = Field(default_factory=list)


class ProfileOut(BaseModel):
    """Profil complet avec expériences, formations et compétences."""

    id: uuid.UUID
    user_id: uuid.UUID
    headline: str | None
    summary: str | None
    city: str | None
    region: str | None
    years_experience: float | None
    highest_degree: str | None
    languages: list[LanguageItem]
    mobility: bool
    salary_expectation: int | None
    version: int
    updated_at: datetime
    experiences: list[ExperienceOut] = Field(default_factory=list)
    education: list[EducationOut] = Field(default_factory=list)
    skills: list[SkillItem] = Field(default_factory=list)


class CVImportDraft(BaseModel):
    """Brouillon structuré extrait d'un CV avant validation utilisateur."""

    headline: str | None = None
    summary: str | None = None
    city: str | None = None
    region: str | None = None
    years_experience: float | None = Field(default=None, ge=0, le=60)
    highest_degree: str | None = None
    languages: list[LanguageItem] = Field(default_factory=list)
    skills: list[SkillItem] = Field(default_factory=list)
    experiences: list[ExperienceIn] = Field(default_factory=list)
    education: list[EducationIn] = Field(default_factory=list)
    raw_text: str = ""


class CVImportResponse(BaseModel):
    """Réponse de l'endpoint /profile/import-cv."""

    file_id: uuid.UUID
    applied: bool
    draft: CVImportDraft
    profile: ProfileOut | None = None
