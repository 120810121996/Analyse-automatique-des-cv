"""Fonctions de tâches asynchrones ouvrant une session dédiée par exécution."""

import uuid

import app.core.database as db_module
from app.services.extraction import process_text_job, process_uploaded_job_file
from app.services.matching import run_matching_task


def enqueue_file_extraction(file_id: uuid.UUID, initial_job_id: uuid.UUID) -> None:
    """Extrait les offres d'un fichier (image ou PDF) avec une session isolée."""
    with db_module.SessionLocal() as db:
        process_uploaded_job_file(db, file_id=file_id, initial_job_id=initial_job_id)


def enqueue_text_extraction(job_id: uuid.UUID, raw_text: str) -> None:
    """Extrait une offre soumise en texte brut avec une session isolée."""
    with db_module.SessionLocal() as db:
        process_text_job(db, job_id=job_id, raw_text=raw_text)


def enqueue_matching(match_id: uuid.UUID) -> None:
    """Calcule un matching offre / profil avec une session isolée."""
    with db_module.SessionLocal() as db:
        run_matching_task(db, match_id=match_id)
