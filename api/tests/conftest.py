"""Fixtures pytest isolant la base SQLite et le répertoire de stockage temporaire."""

import io
from pathlib import Path

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import sessionmaker

import app.core.database as db_module
from app.core.config import get_settings


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Crée un TestClient FastAPI avec une base SQLite et un stockage isolés par test."""
    db_file = tmp_path / "test.db"
    storage_dir = tmp_path / "uploads"
    storage_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("MODEL_PROVIDER", "mock")
    monkeypatch.setenv("FREE_DAILY_QUOTA", "20")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "1000")

    get_settings.cache_clear()
    test_engine = db_module.create_app_engine(f"sqlite:///{db_file}")
    test_session_local = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)

    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "SessionLocal", test_session_local)

    import app.models.entities  # noqa: F401
    db_module.Base.metadata.create_all(bind=test_engine)

    from app.main import create_app

    app = create_app()

    def _override_get_db():
        db = test_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_module.get_db] = _override_get_db

    with TestClient(app) as tc:
        yield tc

    test_engine.dispose()
    get_settings.cache_clear()


def register_and_login(
    client: TestClient,
    email: str = "alice@example.cm",
    password: str = "MotDePasse123!",
    full_name: str = "Alice Mbarga",
) -> dict[str, str]:
    """Inscrit un utilisateur et retourne les en-têtes Bearer."""
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "language": "fr",
            "consent": True,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_png_bytes(color: tuple[int, int, int] = (240, 240, 240)) -> bytes:
    """Génère une image PNG valide en mémoire."""
    img = Image.new("RGB", (400, 300), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_text_pdf_bytes(text: str) -> bytes:
    """Génère un PDF contenant du texte extractible via PyMuPDF."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_scanned_pdf_bytes() -> bytes:
    """Génère un PDF sans texte (image intégrée uniquement) simulant un scan."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 300, 250), stream=make_png_bytes((200, 220, 240)))
    data = doc.tobytes()
    doc.close()
    return data
