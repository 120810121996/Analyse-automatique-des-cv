"""Définition complète des tables SQLAlchemy alignée sur schema.sql."""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import (
    Base,
    EmbeddingVector,
    GUID,
    IntArray,
    JSONBType,
    StringArray,
)


def utcnow() -> datetime:
    """Retourne l'horodatage UTC courant."""
    return datetime.now(timezone.utc)


class User(Base):
    """Compte utilisateur avec consentement horodaté et plan tarifaire."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("language IN ('fr','en')", name="ck_users_language"),
        CheckConstraint("plan IN ('free','premium')", name="ck_users_plan"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    full_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(Text, nullable=False, default="fr")
    plan: Mapped[str] = mapped_column(Text, nullable=False, default="free")
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    profile: Mapped["Profile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    files: Mapped[list["FileRecord"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    job_postings: Mapped[list["JobPosting"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    matches: Mapped[list["Match"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    generated_documents: Mapped[list["GeneratedDocument"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    usage_events: Mapped[list["UsageEvent"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Profile(Base):
    """Profil structuré du candidat, versionné pour historiser les matchings."""

    __tablename__ = "profiles"
    __table_args__ = (UniqueConstraint("user_id", name="uq_profiles_user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(Text, nullable=True)
    region: Mapped[str | None] = mapped_column(Text, nullable=True)
    years_experience: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    highest_degree: Mapped[str | None] = mapped_column(Text, nullable=True)
    languages: Mapped[list[dict]] = mapped_column(JSONBType(), nullable=False, default=list)
    mobility: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    salary_expectation: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingVector(1024), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="profile")
    experiences: Mapped[list["ProfileExperience"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    education: Mapped[list["ProfileEducation"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    skills: Mapped[list["ProfileSkill"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )


class ProfileExperience(Base):
    """Expérience professionnelle rattachée à un profil."""

    __tablename__ = "profile_experiences"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    company: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    profile: Mapped["Profile"] = relationship(back_populates="experiences")


class ProfileEducation(Base):
    """Formation / diplôme rattaché à un profil."""

    __tablename__ = "profile_education"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    degree: Mapped[str] = mapped_column(Text, nullable=False)
    field: Mapped[str | None] = mapped_column(Text, nullable=True)
    school: Mapped[str | None] = mapped_column(Text, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    profile: Mapped["Profile"] = relationship(back_populates="education")


class Skill(Base):
    """Référentiel canonique de compétences et synonymes."""

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    aliases: Mapped[list[str]] = mapped_column(StringArray(), nullable=False, default=list)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingVector(1024), nullable=True)


class ProfileSkill(Base):
    """Association N-N entre un profil et ses compétences maîtrisées."""

    __tablename__ = "profile_skills"
    __table_args__ = (
        CheckConstraint("level IS NULL OR level IN ('debutant','intermediaire','avance')", name="ck_profile_skills_level"),
    )

    profile_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True
    )
    level: Mapped[str | None] = mapped_column(Text, nullable=True)

    profile: Mapped["Profile"] = relationship(back_populates="skills")
    skill: Mapped["Skill"] = relationship()


class FileRecord(Base):
    """Fichier uploadé (capture d'écran, PDF d'offres ou CV)."""

    __tablename__ = "files"
    __table_args__ = (
        UniqueConstraint("user_id", "sha256", name="uq_files_user_sha256"),
        CheckConstraint("kind IN ('job_image','cv')", name="ck_files_kind"),
        CheckConstraint(
            "mime_type IN ('image/png','image/jpeg','image/webp','application/pdf')",
            name="ck_files_mime_type",
        ),
        CheckConstraint("pdf_kind IS NULL OR pdf_kind IN ('text','scanned','mixed')", name="ck_files_pdf_kind"),
        CheckConstraint(
            "processing_status IN ('pending','processing','done','failed')",
            name="ck_files_processing_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    page_count: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    pdf_kind: Mapped[str | None] = mapped_column(Text, nullable=True)
    processing_status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="files")
    job_postings: Mapped[list["JobPosting"]] = relationship(back_populates="file")


class JobPosting(Base):
    """Offre d'emploi extraite depuis une image, un PDF ou du texte brut."""

    __tablename__ = "job_postings"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('image','pdf_text','pdf_scanned','text')",
            name="ck_job_postings_source_type",
        ),
        CheckConstraint(
            "status IN ('pending','processing','extracted','needs_review','failed')",
            name="ck_job_postings_status",
        ),
        Index("idx_jobs_user", "user_id", "created_at"),
        Index("idx_jobs_deadline", "deadline"),
        Index("idx_jobs_file", "file_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("files.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(Text, nullable=False, default="image")
    source_pages: Mapped[list[int] | None] = mapped_column(IntArray(), nullable=True)
    item_index: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")

    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    employer: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    contract_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    min_degree: Mapped[str | None] = mapped_column(Text, nullable=True)
    min_experience_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    languages_required: Mapped[list[str]] = mapped_column(JSONBType(), nullable=False, default=list)
    missions: Mapped[list[str]] = mapped_column(StringArray(), nullable=False, default=list)
    requirements: Mapped[list[str]] = mapped_column(StringArray(), nullable=False, default=list)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    contact: Mapped[dict] = mapped_column(JSONBType(), nullable=False, default=dict)
    apply_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_json: Mapped[dict | None] = mapped_column(JSONBType(), nullable=True)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    model_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingVector(1024), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="job_postings")
    file: Mapped["FileRecord | None"] = relationship(back_populates="job_postings")
    skills: Mapped[list["JobPostingSkill"]] = relationship(
        back_populates="job_posting", cascade="all, delete-orphan"
    )
    corrections: Mapped[list["ExtractionCorrection"]] = relationship(
        back_populates="job_posting", cascade="all, delete-orphan"
    )
    matches: Mapped[list["Match"]] = relationship(
        back_populates="job_posting", cascade="all, delete-orphan"
    )
    applications: Mapped[list["Application"]] = relationship(
        back_populates="job_posting", cascade="all, delete-orphan"
    )
    generated_documents: Mapped[list["GeneratedDocument"]] = relationship(
        back_populates="job_posting", cascade="all, delete-orphan"
    )


class JobPostingSkill(Base):
    """Association N-N entre une offre et les compétences normalisées."""

    __tablename__ = "job_posting_skills"

    job_posting_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("job_postings.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True
    )
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    job_posting: Mapped["JobPosting"] = relationship(back_populates="skills")
    skill: Mapped["Skill"] = relationship()


class ExtractionCorrection(Base):
    """Journal des corrections manuelles pour constituer le jeu de fine-tuning."""

    __tablename__ = "extraction_corrections"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    job_posting_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False
    )
    field: Mapped[str] = mapped_column(Text, nullable=False)
    model_value: Mapped[dict | list | str | int | float | None] = mapped_column(JSONBType(), nullable=True)
    corrected_value: Mapped[dict | list | str | int | float | None] = mapped_column(JSONBType(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    job_posting: Mapped["JobPosting"] = relationship(back_populates="corrections")


class Match(Base):
    """Résultat d'analyse offre / profil historisé par version de profil."""

    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_posting_id", "profile_version", name="uq_matches_user_job_version"),
        CheckConstraint("status IN ('pending','done','failed')", name="ck_matches_status"),
        CheckConstraint("verdict IS NULL OR verdict IN ('bon','partiel','faible')", name="ck_matches_verdict"),
        CheckConstraint("score IS NULL OR (score BETWEEN 0 AND 100)", name="ck_matches_score"),
        Index("idx_matches_user", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    job_posting_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False
    )
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    verdict: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    hard_checks: Mapped[list[dict] | None] = mapped_column(JSONBType(), nullable=True)
    skills_matched: Mapped[list[dict] | None] = mapped_column(JSONBType(), nullable=True)
    skills_missing: Mapped[list[str] | None] = mapped_column(JSONBType(), nullable=True)
    strengths: Mapped[list[str]] = mapped_column(StringArray(), nullable=False, default=list)
    gaps: Mapped[list[str]] = mapped_column(StringArray(), nullable=False, default=list)
    advice: Mapped[list[str]] = mapped_column(StringArray(), nullable=False, default=list)
    llm_model: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="matches")
    job_posting: Mapped["JobPosting"] = relationship(back_populates="matches")


class Application(Base):
    """Suivi des candidatures de l'utilisateur."""

    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "job_posting_id", name="uq_applications_user_job"),
        CheckConstraint(
            "status IN ('to_apply','applied','interview','offer','rejected','abandoned')",
            name="ck_applications_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    job_posting_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, default="to_apply")
    applied_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user: Mapped["User"] = relationship(back_populates="applications")
    job_posting: Mapped["JobPosting"] = relationship(back_populates="applications")


class GeneratedDocument(Base):
    """Lettres de motivation et conseils d'adaptation CV générés par le LLM."""

    __tablename__ = "generated_documents"
    __table_args__ = (
        CheckConstraint("kind IN ('cover_letter','cv_tips')", name="ck_generated_documents_kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    job_posting_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="generated_documents")
    job_posting: Mapped["JobPosting"] = relationship(back_populates="generated_documents")


class UsageEvent(Base):
    """Audit et calcul des quotas journaliers par utilisateur."""

    __tablename__ = "usage_events"
    __table_args__ = (Index("idx_usage_user_day", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer().with_variant(BigInteger, "postgresql"), primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="usage_events")
