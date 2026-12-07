"""Validation par magic bytes et stockage sécurisé des fichiers uploadés."""

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED_MIME_TO_EXT: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}


@dataclass(frozen=True)
class StoredFileInfo:
    """Métadonnées d'un fichier validé et enregistré sur disque."""

    storage_path: str
    mime_type: str
    size_bytes: int
    sha256: str


def detect_mime_from_magic_bytes(data: bytes) -> str | None:
    """Déduit le type MIME réel à partir des octets d'en-tête (jamais du nom de fichier)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def validate_and_read_upload(upload: UploadFile, allowed_mimes: set[str] | None = None) -> tuple[bytes, str, str]:
    """Lit l'upload, vérifie sa taille, son type réel (magic bytes) et calcule son SHA-256."""
    settings = get_settings()
    data = upload.file.read(settings.MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Fichier vide.")
    if len(data) > settings.MAX_UPLOAD_BYTES:
        max_mb = settings.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Fichier trop volumineux (maximum {max_mb} Mo).",
        )

    detected_mime = detect_mime_from_magic_bytes(data)
    accepted = allowed_mimes or set(ALLOWED_MIME_TO_EXT.keys())
    if detected_mime is None or detected_mime not in accepted:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Format de fichier non supporté. Formats acceptés : PNG, JPEG, WEBP, PDF.",
        )

    sha256 = hashlib.sha256(data).hexdigest()
    return data, detected_mime, sha256


def save_bytes_to_storage(user_id: uuid.UUID, data: bytes, mime_type: str, sha256: str) -> StoredFileInfo:
    """Enregistre les octets sous un nom UUID isolé par utilisateur (jamais servi en statique public)."""
    settings = get_settings()
    ext = ALLOWED_MIME_TO_EXT[mime_type]
    user_dir = Path(settings.STORAGE_DIR) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4()}{ext}"
    full_path = user_dir / filename
    full_path.write_bytes(data)

    rel_path = f"{user_id}/{filename}"
    return StoredFileInfo(
        storage_path=rel_path,
        mime_type=mime_type,
        size_bytes=len(data),
        sha256=sha256,
    )


def resolve_storage_path(storage_path: str) -> Path:
    """Résout le chemin disque sécurisé en empêchant toute traversée de répertoire."""
    settings = get_settings()
    base = Path(settings.STORAGE_DIR).resolve()
    target = (base / storage_path).resolve()
    if base not in target.parents and target != base:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chemin de stockage invalide.")
    return target


def delete_stored_file(storage_path: str) -> None:
    """Supprime un fichier physique s'il existe encore."""
    try:
        path = resolve_storage_path(storage_path)
        if path.exists() and path.is_file():
            path.unlink()
    except OSError:
        pass
