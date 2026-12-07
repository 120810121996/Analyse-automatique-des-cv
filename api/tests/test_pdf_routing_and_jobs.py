"""Tests d'upload, magic bytes, déduplication SHA-256, routage PDF et corrections."""

from fastapi.testclient import TestClient

from tests.conftest import (
    make_png_bytes,
    make_scanned_pdf_bytes,
    make_text_pdf_bytes,
    register_and_login,
)


def test_upload_magic_bytes_rejection_and_deduplication(client: TestClient) -> None:
    headers = register_and_login(client)

    # Faux PNG (texte brut déguisé en .png) -> rejet 415
    bad = client.post(
        "/api/v1/jobs/upload",
        headers=headers,
        files={"file": ("fake.png", b"not really a png file", "image/png")},
    )
    assert bad.status_code == 415

    # Vrai PNG -> 202 + extraction mock terminée
    png = make_png_bytes()
    first = client.post(
        "/api/v1/jobs/upload",
        headers=headers,
        files={"file": ("offre.png", png, "image/png")},
    )
    assert first.status_code == 202, first.text
    data1 = first.json()
    assert data1["deduplicated"] is False

    # Ré-upload du même fichier -> dédupliqué
    second = client.post(
        "/api/v1/jobs/upload",
        headers=headers,
        files={"file": ("offre_copy.png", png, "image/png")},
    )
    assert second.status_code == 202
    assert second.json()["deduplicated"] is True
    assert second.json()["file_id"] == data1["file_id"]

    # Aperçu du fichier protégé par auth et isolé d'un autre utilisateur
    content_ok = client.get(f"/api/v1/files/{data1['file_id']}/content", headers=headers)
    assert content_ok.status_code == 200

    other_headers = register_and_login(client, email="bob@example.cm")
    content_forbidden = client.get(f"/api/v1/files/{data1['file_id']}/content", headers=other_headers)
    assert content_forbidden.status_code == 404


def test_pdf_text_vs_scanned_routing_and_corrections(client: TestClient) -> None:
    headers = register_and_login(client)

    text_pdf = make_text_pdf_bytes(
        "Poste : Développeur Backend Python\n"
        "Entreprise : Tech Cameroun SARL\n"
        "Lieu : Yaoundé\n"
        "Contrat : CDI\n"
        "Diplôme requis : Licence\n"
        "2 ans d'expérience minimum\n"
        "Langues : Français et Anglais\n"
        "Date limite : 2026-12-31\n"
        "- Maîtrise de Python, FastAPI et SQL\n"
        "- Développer des API REST robustes\n"
        "Contact : recrutement@tech.cm"
    )
    up_text = client.post(
        "/api/v1/jobs/upload",
        headers=headers,
        files={"file": ("offre_texte.pdf", text_pdf, "application/pdf")},
    )
    assert up_text.status_code == 202
    file_id = up_text.json()["file_id"]
    job_id = up_text.json()["job_id"]

    file_status = client.get(f"/api/v1/files/{file_id}", headers=headers)
    assert file_status.status_code == 200
    f_body = file_status.json()
    assert f_body["pdf_kind"] == "text"
    assert f_body["status"] == "done"
    assert len(f_body["jobs"]) == 1

    job_resp = client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert job_resp.status_code == 200
    j_body = job_resp.json()
    assert j_body["source_type"] == "pdf_text"
    assert j_body["employer"] == "Tech Cameroun SARL"
    assert "Python" in j_body["skills"]

    # Correction utilisateur -> doit passer en extracted et enregistrer la correction
    patched = client.patch(
        f"/api/v1/jobs/{job_id}",
        headers=headers,
        json={"title": "Développeur Python / FastAPI", "skills": ["Python", "FastAPI", "SQL", "PostgreSQL"]},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Développeur Python / FastAPI"
    assert "PostgreSQL" in patched.json()["skills"]

    # PDF scanné (image uniquement) -> routage pdf_scanned
    scan_pdf = make_scanned_pdf_bytes()
    up_scan = client.post(
        "/api/v1/jobs/upload",
        headers=headers,
        files={"file": ("affiche_scan.pdf", scan_pdf, "application/pdf")},
    )
    assert up_scan.status_code == 202
    scan_file_status = client.get(f"/api/v1/files/{up_scan.json()['file_id']}", headers=headers)
    assert scan_file_status.status_code == 200
    assert scan_file_status.json()["pdf_kind"] == "scanned"
