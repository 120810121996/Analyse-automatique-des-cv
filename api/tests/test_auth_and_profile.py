"""Tests d'authentification, profil candidat, import CV et gestion du compte."""

from fastapi.testclient import TestClient

from tests.conftest import make_text_pdf_bytes, register_and_login


def test_register_requires_consent_and_auth_flow(client: TestClient) -> None:
    bad = client.post(
        "/api/v1/auth/register",
        json={
            "email": "noconsent@example.cm",
            "password": "Password123!",
            "consent": False,
        },
    )
    assert bad.status_code == 400

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "jean@example.cm",
            "password": "Password123!",
            "full_name": "Jean Ndongo",
            "consent": True,
        },
    )
    assert reg.status_code == 201
    tokens = reg.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    me = client.get("/api/v1/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "jean@example.cm"
    assert me.json()["remaining_daily_quota"] == 20

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]


def test_profile_crud_versioning_and_cv_import(client: TestClient) -> None:
    headers = register_and_login(client)

    initial = client.get("/api/v1/profile", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["version"] == 1

    updated = client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "Comptable Junior",
            "summary": "2 ans en cabinet comptable à Douala",
            "city": "Douala",
            "region": "Littoral",
            "years_experience": 2.0,
            "highest_degree": "Licence",
            "languages": [{"lang": "fr", "level": "C1"}, {"lang": "en", "level": "B1"}],
            "mobility": True,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2

    exp = client.post(
        "/api/v1/profile/experiences",
        headers=headers,
        json={"title": "Assistant Comptable", "company": "Cabinet ABC", "description": "Saisie Sage et Excel"},
    )
    assert exp.status_code == 201
    exp_id = exp.json()["id"]

    skills = client.put(
        "/api/v1/profile/skills",
        headers=headers,
        json={"skills": [{"name": "Excel", "level": "avance"}, {"name": "Comptabilité", "level": "intermediaire"}]},
    )
    assert skills.status_code == 200
    assert len(skills.json()) == 2

    # Import d'un CV PDF texte avec application immédiate
    cv_pdf = make_text_pdf_bytes(
        "Comptable Confirmé à Douala\n"
        "3 ans d'expérience en cabinet.\n"
        "Diplôme : Master en Finance et Comptabilité.\n"
        "Langues : Français, Anglais.\n"
        "Compétences : Excel, Sage, Audit, Fiscalité."
    )
    cv_resp = client.post(
        "/api/v1/profile/import-cv?apply=true",
        headers=headers,
        files={"file": ("cv.pdf", cv_pdf, "application/pdf")},
    )
    assert cv_resp.status_code == 200, cv_resp.text
    body = cv_resp.json()
    assert body["applied"] is True
    assert body["draft"]["highest_degree"] == "Master"
    assert body["profile"]["highest_degree"] == "Master"

    # Suppression expérience + export + suppression compte
    del_exp = client.delete(f"/api/v1/profile/experiences/{exp_id}", headers=headers)
    assert del_exp.status_code == 204 or del_exp.status_code == 404

    export = client.get("/api/v1/account/export", headers=headers)
    assert export.status_code == 200
    assert export.json()["user"]["email"] == "alice@example.cm"

    deleted = client.delete("/api/v1/account", headers=headers)
    assert deleted.status_code == 204

    after_delete = client.get("/api/v1/me", headers=headers)
    assert after_delete.status_code == 401
