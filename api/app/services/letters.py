"""Génération de lettres de motivation et de conseils d'adaptation du CV."""

import json

from app.core.config import get_settings
from app.models.entities import JobPosting, Match, Profile, User
from app.services.model_clients import ModelClients


def generate_cover_letter_and_tips(
    user: User,
    profile: Profile,
    job: JobPosting,
    latest_match: Match | None,
    tone: str = "formel",
) -> tuple[str, str]:
    """Génère une lettre de motivation personnalisée et des conseils d'adaptation CV."""
    settings = get_settings()
    clients = ModelClients()

    if settings.MODEL_PROVIDER == "mock":
        candidate_name = user.full_name or "Candidat(e)"
        title = job.title or "le poste proposé"
        employer = job.employer or "votre organisation"
        skills_list = [ps.skill.name for ps in profile.skills if ps.skill][:5]
        skills_str = ", ".join(skills_list) if skills_list else "mes compétences opérationnelles"
        exp_years = f"{float(profile.years_experience):g} an(s)" if profile.years_experience else "une solide formation"

        letter = (
            f"Objet : Candidature au poste de {title}\n\n"
            f"Madame, Monsieur,\n\n"
            f"C'est avec un vif intérêt que je soumets ma candidature pour le poste de {title} au sein de {employer}. "
            f"Titulaire d'un niveau {profile.highest_degree or 'adapté'} et fort(e) de {exp_years}, "
            f"j'ai développé une maîtrise concrète en {skills_str}.\n\n"
            f"Votre annonce mentionne des enjeux auxquels mon parcours répond directement, et je serais ravi(e) "
            f"de contribuer efficacement aux missions de votre équipe"
            f"{f' à {job.location}' if job.location else ''}.\n\n"
            f"Dans l'attente d'un entretien, je vous prie d'agréer, Madame, Monsieur, "
            f"l'expression de mes salutations distinguées.\n\n"
            f"{candidate_name}"
        )

        tips_lines = [f"Adaptation du CV pour « {title} » :"]
        if latest_match and latest_match.skills_matched:
            matched_names = [item["skill"] for item in latest_match.skills_matched[:4]]
            tips_lines.append(f"- Mettre en haut du CV les mots-clés déjà validés : {', '.join(matched_names)}.")
        if latest_match and latest_match.skills_missing:
            tips_lines.append(
                f"- Clarifier ou préparer un argumentaire sur les points manquants : {', '.join(latest_match.skills_missing[:4])}."
            )
        tips_lines.append(f"- Adapter le titre du CV vers : « {title} » si votre expérience le justifie.")
        return letter, "\n".join(tips_lines)

    payload = {
        "candidate": {
            "full_name": user.full_name,
            "headline": profile.headline,
            "years_experience": float(profile.years_experience) if profile.years_experience else None,
            "highest_degree": profile.highest_degree,
            "skills": [ps.skill.name for ps in profile.skills if ps.skill],
            "experiences": [
                {"title": e.title, "company": e.company, "description": e.description}
                for e in profile.experiences
            ],
        },
        "job": {
            "title": job.title,
            "employer": job.employer,
            "location": job.location,
            "missions": job.missions,
            "requirements": job.requirements,
        },
        "tone": tone,
    }
    system_letter = (
        "Tu rédiges une lettre de motivation en français, concise et professionnelle, au ton demandé. "
        "N'invente aucune expérience ni compétence absente des données candidat."
    )
    letter = clients.chat_text(system_letter, json.dumps(payload, ensure_ascii=False), temperature=0.3)

    system_tips = (
        "Donne 4 à 6 conseils concrets et factuels sous forme de liste à puces pour adapter le CV du candidat "
        "à cette offre, sans jamais suggérer de mentir."
    )
    tips = clients.chat_text(system_tips, json.dumps(payload, ensure_ascii=False), temperature=0.2)
    return letter, tips
