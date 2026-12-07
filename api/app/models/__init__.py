"""Modèles ORM SQLAlchemy."""

from app.models.entities import (
    Application,
    ExtractionCorrection,
    FileRecord,
    GeneratedDocument,
    JobPosting,
    JobPostingSkill,
    Match,
    Profile,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    Skill,
    UsageEvent,
    User,
)

__all__ = [
    "User",
    "Profile",
    "ProfileExperience",
    "ProfileEducation",
    "Skill",
    "ProfileSkill",
    "FileRecord",
    "JobPosting",
    "JobPostingSkill",
    "ExtractionCorrection",
    "Match",
    "Application",
    "GeneratedDocument",
    "UsageEvent",
]
