"""Moteur de matching en 3 couches : règles dures, similarité sémantique, puis analyse LLM contrainte."""

import json
import re
import uuid
from typing import Literal

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import JobPosting, Match, Profile
from app.schemas.matches import HardCheck, MatchLLMAnalysis, SkillMatch
from app.services.model_clients import ModelClients, cosine_similarity

DEGREE_RANK: dict[str, int] = {
    "cep": 1,
    "bepc": 2,
    "cap": 2,
    "bep": 2,
    "probatoire": 3,
    "bac": 4,
    "baccalaureat": 4,
    "bac+1": 4,
    "bts": 5,
    "dut": 5,
    "deug": 5,
    "bac+2": 5,
    "hnd": 5,
    "licence": 6,
    "bachelor": 6,
    "bac+3": 6,
    "maitrise": 7,
    "bac+4": 7,
    "master": 8,
    "mba": 8,
    "ingenieur": 8,
    "bac+5": 8,
    "doctorat": 9,
    "phd": 9,
}


def _normalize_text(value: str | None) -> str:
    if not value:
        return ""
    cleaned = value.lower().strip()
    for src, dst in [("é", "e"), ("è", "e"), ("ê", "e"), ("à", "a"), ("î", "i"), ("ô", "o"), ("û", "u"), ("ç", "c")]:
        cleaned = cleaned.replace(src, dst)
    return cleaned


def _degree_level(degree: str | None) -> int | None:
    norm = _normalize_text(degree)
    if not norm:
        return None
    for key, rank in sorted(DEGREE_RANK.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(key)}\b", norm) or key.replace("+", r"\+") in norm:
            return rank
    return None


def _normalize_lang(lang: str) -> str:
    norm = _normalize_text(lang)
    if norm.startswith(("fr", "french")):
        return "fr"
    if norm.startswith(("en", "angl", "english")):
        return "en"
    return norm[:2] if len(norm) >= 2 else norm


def evaluate_hard_checks(profile: Profile, job: JobPosting) -> list[HardCheck]:
    """Évalue les critères éliminatoires de manière 100 % déterministe (aucun LLM)."""
    checks: list[HardCheck] = []

    if job.min_degree:
        req_rank = _degree_level(job.min_degree)
        have_rank = _degree_level(profile.highest_degree)
        if req_rank is not None and have_rank is not None:
            ok = have_rank >= req_rank
        else:
            ok = bool(profile.highest_degree and _normalize_text(job.min_degree) in _normalize_text(profile.highest_degree))
        checks.append(
            HardCheck(
                criterion="diplome",
                required=job.min_degree,
                have=profile.highest_degree or "Non renseigné",
                ok=ok,
            )
        )

    if job.min_experience_years is not None:
        req_years = float(job.min_experience_years)
        have_years = float(profile.years_experience or 0)
        checks.append(
            HardCheck(
                criterion="experience",
                required=f"{req_years:g} an(s)",
                have=f"{have_years:g} an(s)",
                ok=have_years >= req_years,
            )
        )

    if job.languages_required:
        profile_langs = {_normalize_lang(item.get("lang", "")) for item in (profile.languages or []) if item.get("lang")}
        req_langs = [_normalize_lang(lang) for lang in job.languages_required if lang]
        missing_langs = [lang for lang in req_langs if lang and lang not in profile_langs]
        checks.append(
            HardCheck(
                criterion="langues",
                required=", ".join(job.languages_required),
                have=", ".join(sorted(profile_langs)) or "Aucune",
                ok=len(missing_langs) == 0,
            )
        )

    if job.location:
        job_loc = _normalize_text(job.location)
        prof_city = _normalize_text(profile.city)
        prof_region = _normalize_text(profile.region)
        same_place = bool((prof_city and prof_city in job_loc) or (prof_region and prof_region in job_loc))
        ok = same_place or bool(profile.mobility)
        have_desc = profile.city or profile.region or "Non renseignée"
        if profile.mobility and not same_place:
            have_desc = f"{have_desc} (mobilité acceptée)"
        checks.append(
            HardCheck(
                criterion="localisation",
                required=job.location,
                have=have_desc,
                ok=ok,
            )
        )

    return checks


def match_skills_semantic(
    profile: Profile,
    job: JobPosting,
    clients: ModelClients,
    threshold: float = 0.62,
) -> tuple[list[SkillMatch], list[str]]:
    """Compare les compétences de l'offre et du profil via alias exacts + similarité d'embeddings."""
    req_skills = [link.skill for link in job.skills if link.skill is not None]
    if not req_skills and job.extracted_json:
        raw_skill_names = job.extracted_json.get("skills") or []
    else:
        raw_skill_names = [s.name for s in req_skills]

    if not raw_skill_names:
        return [], []

    profile_skill_entries: list[tuple[str, list[float] | None, str]] = []
    for p_skill in profile.skills:
        if p_skill.skill is not None:
            level = f" (niveau {p_skill.level})" if p_skill.level else ""
            profile_skill_entries.append(
                (p_skill.skill.name, p_skill.skill.embedding, f"Compétence déclarée : {p_skill.skill.name}{level}")
            )
            for alias in p_skill.skill.aliases or []:
                profile_skill_entries.append(
                    (alias, p_skill.skill.embedding, f"Compétence déclarée : {p_skill.skill.name}{level}")
                )

    for exp in profile.experiences:
        evidence = f"Expérience : {exp.title}" + (f" chez {exp.company}" if exp.company else "")
        profile_skill_entries.append((f"{exp.title} {exp.description or ''}", None, evidence))

    # Calcul des embeddings manquants en un seul batch si nécessaire
    texts_to_embed: list[str] = []
    req_vectors: list[list[float]] = []
    for idx, name in enumerate(raw_skill_names):
        if idx < len(req_skills) and req_skills[idx].embedding:
            req_vectors.append(req_skills[idx].embedding)
        else:
            texts_to_embed.append(name)
            req_vectors.append([])

    if texts_to_embed:
        computed = clients.embed_texts(texts_to_embed)
        c_idx = 0
        for i, vec in enumerate(req_vectors):
            if not vec:
                req_vectors[i] = computed[c_idx]
                c_idx += 1

    missing_prof_texts = [entry[0] for entry in profile_skill_entries if entry[1] is None]
    prof_computed = clients.embed_texts(missing_prof_texts) if missing_prof_texts else []
    pc_idx = 0
    resolved_prof: list[tuple[str, list[float], str]] = []
    for label, emb, evidence in profile_skill_entries:
        if emb is None:
            emb = prof_computed[pc_idx]
            pc_idx += 1
        resolved_prof.append((label, emb, evidence))

    matched: list[SkillMatch] = []
    missing: list[str] = []

    for req_name, req_vec in zip(raw_skill_names, req_vectors):
        req_norm = _normalize_text(req_name)
        best_score = -1.0
        best_evidence = None

        for p_label, p_vec, evidence in resolved_prof:
            p_norm = _normalize_text(p_label)
            if req_norm and (req_norm == p_norm or req_norm in p_norm):
                best_score = 1.0
                best_evidence = evidence
                break
            sim = cosine_similarity(req_vec, p_vec)
            if sim > best_score:
                best_score = sim
                best_evidence = evidence

        if best_score >= threshold and best_evidence:
            matched.append(SkillMatch(skill=req_name, evidence=best_evidence))
        else:
            missing.append(req_name)

    return matched, missing


def _compute_score_and_verdict(
    hard_checks: list[HardCheck],
    matched_count: int,
    missing_count: int,
) -> tuple[int, Literal["bon", "partiel", "faible"]]:
    """Calcule le score et le verdict à partir des règles dures et du ratio de compétences."""
    total_skills = matched_count + missing_count
    skill_ratio = (matched_count / total_skills) if total_skills > 0 else 0.7

    if hard_checks:
        passed_hard = sum(1 for hc in hard_checks if hc.ok)
        hard_ratio = passed_hard / len(hard_checks)
    else:
        hard_ratio = 0.8

    score = int(round((hard_ratio * 45 + skill_ratio * 55)))
    score = max(0, min(100, score))

    critical_failed = any((not hc.ok) and hc.criterion in {"diplome", "experience"} for hc in hard_checks)
    if score >= 75 and not critical_failed:
        verdict: Literal["bon", "partiel", "faible"] = "bon"
    elif score >= 45:
        verdict = "partiel"
    else:
        verdict = "faible"
    return score, verdict


def _llm_explain_match(
    profile: Profile,
    job: JobPosting,
    hard_checks: list[HardCheck],
    matched: list[SkillMatch],
    missing: list[str],
    clients: ModelClients,
) -> MatchLLMAnalysis:
    """Fait rédiger l'explication pédagogique par le LLM en le contraignant strictement aux faits."""
    settings = get_settings()
    if settings.MODEL_PROVIDER == "mock":
        strengths = [f"{hc.criterion.capitalize()} conforme ({hc.have})" for hc in hard_checks if hc.ok]
        if matched:
            strengths.append(f"Compétences alignées : {', '.join(m.skill for m in matched[:4])}")
        if not strengths:
            strengths.append("Motivation et potentiel d'adaptation à valoriser dans la lettre.")

        gaps = [f"{hc.criterion.capitalize()} : demandé {hc.required}, profil {hc.have}" for hc in hard_checks if not hc.ok]
        if missing:
            gaps.append(f"Compétences non identifiées dans le profil : {', '.join(missing[:5])}")

        advice: list[str] = []
        if matched:
            advice.append(f"Mettre en avant dès l'en-tête du CV : {', '.join(m.skill for m in matched[:3])}.")
        if missing:
            advice.append(f"Mentionner toute formation ou expérience connexe liée à : {', '.join(missing[:3])}.")
        if not advice:
            advice.append("Personnaliser le résumé du CV avec les mots-clés exacts des missions de l'offre.")

        return MatchLLMAnalysis(
            skills_matched=matched,
            strengths=strengths,
            gaps=gaps,
            advice=advice,
        )

    profile_payload = {
        "headline": profile.headline,
        "summary": profile.summary,
        "city": profile.city,
        "years_experience": float(profile.years_experience) if profile.years_experience is not None else None,
        "highest_degree": profile.highest_degree,
        "languages": profile.languages,
        "skills": [ps.skill.name for ps in profile.skills if ps.skill],
        "experiences": [
            {"title": e.title, "company": e.company, "description": e.description}
            for e in profile.experiences
        ],
        "education": [
            {"degree": ed.degree, "field": ed.field, "school": ed.school, "year": ed.year}
            for ed in profile.education
        ],
    }
    job_payload = {
        "title": job.title,
        "employer": job.employer,
        "location": job.location,
        "min_degree": job.min_degree,
        "min_experience_years": float(job.min_experience_years) if job.min_experience_years is not None else None,
        "missions": job.missions,
        "requirements": job.requirements,
    }
    facts = {
        "hard_checks": [hc.model_dump() for hc in hard_checks],
        "skills_matched_initial": [m.model_dump() for m in matched],
        "skills_missing_initial": missing,
    }

    system_prompt = (
        "Tu es un conseiller carrière rigoureux. "
        "CONTRAINTE ABSOLUE : appuie-toi UNIQUEMENT sur le JSON du profil fourni. "
        "N'invente JAMAIS de compétence ou d'expérience absente du profil. "
        "Pour chaque compétence dans skills_matched, cite une preuve exacte issue du profil. "
        "Retourne un JSON conforme à : {skills_matched: [{skill, evidence}], strengths: [str], gaps: [str], advice: [str]}."
    )
    user_msg = json.dumps({"profile": profile_payload, "job": job_payload, "facts": facts}, ensure_ascii=False)
    raw = clients.chat_json(system_prompt, user_msg, use_vlm=False, temperature=0.1)
    try:
        parsed = MatchLLMAnalysis.model_validate(raw)
        if not parsed.skills_matched and matched:
            parsed.skills_matched = matched
        return parsed
    except ValidationError:
        return MatchLLMAnalysis(skills_matched=matched, strengths=[], gaps=[], advice=[])


def run_matching_task(db: Session, match_id: uuid.UUID) -> None:
    """Exécute le matching complet et persiste le résultat dans la table matches."""
    settings = get_settings()
    clients = ModelClients()
    match = db.get(Match, match_id)
    if match is None:
        return

    try:
        job = db.get(JobPosting, match.job_posting_id)
        profile = match.user.profile if match.user else None
        if job is None or profile is None:
            raise ValueError("Profil ou offre introuvable pour le calcul du matching.")

        hard_checks = evaluate_hard_checks(profile, job)
        matched, missing = match_skills_semantic(profile, job, clients)
        score, verdict = _compute_score_and_verdict(hard_checks, len(matched), len(missing))
        analysis = _llm_explain_match(profile, job, hard_checks, matched, missing, clients)

        match.status = "done"
        match.verdict = verdict
        match.score = score
        match.hard_checks = [hc.model_dump() for hc in hard_checks]
        match.skills_matched = [sm.model_dump() for sm in analysis.skills_matched]
        match.skills_missing = missing
        match.strengths = analysis.strengths
        match.gaps = analysis.gaps
        match.advice = analysis.advice
        match.llm_model = f"{settings.LLM_MODEL}@{'mock' if settings.MODEL_PROVIDER == 'mock' else 'v1'}"
        match.error_message = None
        db.commit()
    except Exception as exc:
        match.status = "failed"
        match.error_message = str(exc)
        db.commit()
