"""Tests du moteur de matching en 3 couches, lettres de motivation et suivi candidatures."""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_matching_idempotency_cover_letter_and_applications(client: TestClient) -> None:
    headers = register_and_login(client)

    # 1. Renseigner le profil candidat
    client.put(
        "/api/v1/profile",
        headers=headers,
        json={
            "headline": "Comptable",
            "city": "Douala",
            "years_experience": 3.0,
            "highest_degree": "Master",
            "languages": [{"lang": "fr", "level": "C1"}, {"lang": "en", "level": "B2"}],
            "mobility": False,
        },
    )
    client.put(
        "/api/v1/profile/skills",
        headers=headers,
        json={"skills": [{"name": "Excel", "level": "avance"}, {"name": "Comptabilité", "level": "avance"}]},
    )

    # 2. Soumettre une offre en texte brut avec date limite proche
    deadline_str = (date.today() + timedelta(days=5)).isoformat()
    sub = client.post(
        "/api/v1/jobs/text",
        headers=headers,
        json={
            "raw_text": (
                "Poste : Comptable Senior\n"
                "Entreprise : Groupe Littoral\n"
                "Lieu : Douala\n"
                "Contrat : CDI\n"
                "Diplôme : Licence en comptabilité\n"
                "2 ans d'expérience minimum\n"
                "Langues : Français et Anglais\n"
                f"Date limite : {deadline_str}\n"
                "Compétences requises : Excel, Comptabilité, Sage."
            )
        },
    )
    assert sub.status_code == 202
    job_id = sub.json()["id"]

    # 3. Lancer le matching -> idempotent sur la même version de profil
    m1 = client.post(f"/api/v1/jobs/{job_id}/match", headers=headers)
    assert m1.status_code == 202
    match_res = client.get(f"/api/v1/jobs/{job_id}/match", headers=headers)
    assert match_res.status_code == 200
    body = match_res.json()
    assert body["status"] == "done"
    assert body["verdict"] in {"bon", "partiel"}
    assert body["score"] >= 60
    assert any(hc["criterion"] == "diplome" and hc["ok"] for hc in body["hard_checks"])
    assert any(sm["skill"] == "Excel" for sm in body["skills_matched"])
    assert "Sage" in body["skills_missing"]

    m2 = client.post(f"/api/v1/jobs/{job_id}/match", headers=headers)
    assert m2.status_code == 202
    assert m2.json()["id"] == body["id"]

    # 4. Générer lettre de motivation + conseils CV
    docs = client.post(f"/api/v1/jobs/{job_id}/cover-letter?tone=formel", headers=headers)
    assert docs.status_code == 200
    kinds = {d["kind"] for d in docs.json()}
    assert kinds == {"cover_letter", "cv_tips"}

    listed_docs = client.get(f"/api/v1/jobs/{job_id}/documents", headers=headers)
    assert listed_docs.status_code == 200
    assert len(listed_docs.json()) == 2

    # 5. Suivi des candidatures + échéances
    app_create = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"job_posting_id": job_id, "status": "to_apply", "notes": "Préparer dossier PDF"},
    )
    assert app_create.status_code == 201
    app_id = app_create.json()["id"]

    deadlines = client.get("/api/v1/applications/deadlines?days=10", headers=headers)
    assert deadlines.status_code == 200
    assert len(deadlines.json()) == 1

    app_patch = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers,
        json={"status": "applied"},
    )
    assert app_patch.status_code == 200
    assert app_patch.json()["status"] == "applied"
    assert app_patch.json()["applied_at"] is not None
