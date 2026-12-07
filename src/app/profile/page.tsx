"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FileUp, Loader2, Plus, Save, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/lib/api";
import type { CVImportDraft, Profile, SkillItem } from "@/types/api";

export default function ProfilePage() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [headline, setHeadline] = useState("");
  const [summary, setSummary] = useState("");
  const [city, setCity] = useState("");
  const [region, setRegion] = useState("");
  const [yearsExp, setYearsExp] = useState("");
  const [highestDegree, setHighestDegree] = useState("");
  const [mobility, setMobility] = useState(false);
  const [salaryExp, setSalaryExp] = useState("");
  const [langsText, setLangsText] = useState("fr:C1");
  const [skillsText, setSkillsText] = useState("");

  // Expérience & formation rapides
  const [expTitle, setExpTitle] = useState("");
  const [expCompany, setExpCompany] = useState("");
  const [expDesc, setExpDesc] = useState("");
  const [eduDegree, setEduDegree] = useState("");
  const [eduField, setEduField] = useState("");
  const [eduSchool, setEduSchool] = useState("");
  const [eduYear, setEduYear] = useState("");

  const [cvDraft, setCvDraft] = useState<CVImportDraft | null>(null);
  const [importingCv, setImportingCv] = useState(false);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const hydrate = useCallback((p: Profile) => {
    setProfile(p);
    setHeadline(p.headline || "");
    setSummary(p.summary || "");
    setCity(p.city || "");
    setRegion(p.region || "");
    setYearsExp(p.years_experience !== null ? String(p.years_experience) : "");
    setHighestDegree(p.highest_degree || "");
    setMobility(p.mobility);
    setSalaryExp(p.salary_expectation !== null ? String(p.salary_expectation) : "");
    setLangsText(
      p.languages.map((l) => (l.level ? `${l.lang}:${l.level}` : l.lang)).join(", ") || "fr"
    );
    setSkillsText(p.skills.map((s) => s.name).join(", "));
  }, []);

  useEffect(() => {
    void api
      .getProfile()
      .then(hydrate)
      .catch((err) => setError(err instanceof ApiError ? err.detail : "Erreur chargement profil."));
  }, [hydrate]);

  async function handleSaveProfile(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setFeedback(null);
    try {
      const parsedLangs = langsText
        .split(",")
        .map((token) => token.trim())
        .filter(Boolean)
        .map((token) => {
          const [lang, level] = token.split(":").map((s) => s.trim());
          return { lang, level: level || null };
        });

      const updated = await api.updateProfile({
        headline: headline.trim() || null,
        summary: summary.trim() || null,
        city: city.trim() || null,
        region: region.trim() || null,
        years_experience: yearsExp ? Number(yearsExp) : null,
        highest_degree: highestDegree.trim() || null,
        languages: parsedLangs,
        mobility,
        salary_expectation: salaryExp ? Number(salaryExp) : null,
      });

      const skillItems: SkillItem[] = skillsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((name) => ({ name, level: "intermediaire" }));
      await api.replaceSkills(skillItems);

      const refreshed = await api.getProfile();
      hydrate(refreshed || updated);
      setFeedback(`Profil enregistré (version ${refreshed.version}).`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Erreur lors de l'enregistrement.");
    } finally {
      setSaving(false);
    }
  }

  async function handleCvUpload(file: File) {
    setImportingCv(true);
    setError(null);
    setFeedback(null);
    try {
      const resp = await api.importCv(file, false);
      setCvDraft(resp.draft);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Échec de lecture du CV.");
    } finally {
      setImportingCv(false);
    }
  }

  function applyDraftToForm() {
    if (!cvDraft) return;
    if (cvDraft.headline) setHeadline(cvDraft.headline);
    if (cvDraft.summary) setSummary(cvDraft.summary);
    if (cvDraft.city) setCity(cvDraft.city);
    if (cvDraft.region) setRegion(cvDraft.region);
    if (cvDraft.years_experience !== null) setYearsExp(String(cvDraft.years_experience));
    if (cvDraft.highest_degree) setHighestDegree(cvDraft.highest_degree);
    if (cvDraft.languages.length > 0) {
      setLangsText(cvDraft.languages.map((l) => (l.level ? `${l.lang}:${l.level}` : l.lang)).join(", "));
    }
    if (cvDraft.skills.length > 0) {
      setSkillsText(cvDraft.skills.map((s) => s.name).join(", "));
    }
    setCvDraft(null);
    setFeedback("Brouillon du CV chargé dans le formulaire. Vérifiez puis cliquez sur Enregistrer.");
  }

  async function handleAddExperience(e: React.FormEvent) {
    e.preventDefault();
    if (!expTitle.trim()) return;
    await api.addExperience({
      title: expTitle.trim(),
      company: expCompany.trim() || null,
      start_date: null,
      end_date: null,
      description: expDesc.trim() || null,
    });
    setExpTitle("");
    setExpCompany("");
    setExpDesc("");
    hydrate(await api.getProfile());
  }

  async function handleAddEducation(e: React.FormEvent) {
    e.preventDefault();
    if (!eduDegree.trim()) return;
    await api.addEducation({
      degree: eduDegree.trim(),
      field: eduField.trim() || null,
      school: eduSchool.trim() || null,
      year: eduYear ? Number(eduYear) : null,
    });
    setEduDegree("");
    setEduField("");
    setEduSchool("");
    setEduYear("");
    hydrate(await api.getProfile());
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Mon Profil & CV</h1>
            <p className="text-sm text-slate-600">
              {profile ? `Version actuelle du profil : v${profile.version}` : "Chargement…"}
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm font-semibold text-emerald-800 hover:bg-emerald-100">
            {importingCv ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
            {importingCv ? "Analyse du CV…" : "Importer un CV (PDF / image)"}
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.webp"
              className="hidden"
              disabled={importingCv}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleCvUpload(f);
              }}
            />
          </label>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}
        {feedback && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
            {feedback}
          </div>
        )}

        {/* Prévisualisation du brouillon CV avant validation */}
        {cvDraft && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-sm font-bold text-amber-900">
                  Brouillon extrait depuis votre CV (à valider)
                </h2>
                <p className="text-xs text-amber-800">
                  Diplôme détecté : {cvDraft.highest_degree || "—"} • Compétences :{" "}
                  {cvDraft.skills.map((s) => s.name).join(", ") || "—"}
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setCvDraft(null)}
                  className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-900"
                >
                  Ignorer
                </button>
                <button
                  type="button"
                  onClick={applyDraftToForm}
                  className="rounded-lg bg-amber-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-800"
                >
                  Pré-remplir le formulaire
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Formulaire principal */}
        <form
          onSubmit={handleSaveProfile}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Informations générales & compétences</h2>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Save className="h-4 w-4" />
              {saving ? "Enregistrement…" : "Enregistrer le profil"}
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Titre / Poste visé</label>
              <input
                type="text"
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                placeholder="Ex. Comptable junior"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Plus haut diplôme</label>
              <input
                type="text"
                value={highestDegree}
                onChange={(e) => setHighestDegree(e.target.value)}
                placeholder="Ex. Bac, BTS, Licence, Master"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Ville</label>
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="Ex. Douala, Yaoundé"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Région</label>
              <input
                type="text"
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                placeholder="Ex. Littoral, Centre"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Années d&apos;expérience</label>
              <input
                type="number"
                step="0.5"
                min="0"
                value={yearsExp}
                onChange={(e) => setYearsExp(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">
                Langues (ex. fr:C1, en:B2)
              </label>
              <input
                type="text"
                value={langsText}
                onChange={(e) => setLangsText(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">
                Prétention salariale (FCFA, optionnel)
              </label>
              <input
                type="number"
                min="0"
                value={salaryExp}
                onChange={(e) => setSalaryExp(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <label className="flex items-center gap-2 pt-5 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={mobility}
                onChange={(e) => setMobility(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-emerald-600"
              />
              Mobilité géographique acceptée (prêt à déménager)
            </label>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Compétences (séparées par des virgules)
            </label>
            <input
              type="text"
              value={skillsText}
              onChange={(e) => setSkillsText(e.target.value)}
              placeholder="Excel, Sage, Comptabilité, Audit, Anglais"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Résumé du parcours</label>
            <textarea
              rows={3}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </form>

        {/* Expériences & Formations */}
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-bold text-slate-900">Expériences</h2>
            <ul className="space-y-2">
              {profile?.experiences.map((exp) => (
                <li
                  key={exp.id}
                  className="flex items-start justify-between rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm"
                >
                  <div>
                    <div className="font-semibold text-slate-900">{exp.title}</div>
                    <div className="text-xs text-slate-600">{exp.company}</div>
                    {exp.description && <p className="mt-1 text-xs text-slate-700">{exp.description}</p>}
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.deleteExperience(exp.id);
                      hydrate(await api.getProfile());
                    }}
                    className="text-red-500 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
            <form onSubmit={handleAddExperience} className="space-y-2 border-t border-slate-100 pt-3">
              <div className="grid gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  required
                  value={expTitle}
                  onChange={(e) => setExpTitle(e.target.value)}
                  placeholder="Poste occupé"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  type="text"
                  value={expCompany}
                  onChange={(e) => setExpCompany(e.target.value)}
                  placeholder="Entreprise / Organisation"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <input
                type="text"
                value={expDesc}
                onChange={(e) => setExpDesc(e.target.value)}
                placeholder="Missions / outils utilisés"
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
              >
                <Plus className="h-3.5 w-3.5" /> Ajouter une expérience
              </button>
            </form>
          </section>

          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-bold text-slate-900">Formations & Diplômes</h2>
            <ul className="space-y-2">
              {profile?.education.map((edu) => (
                <li
                  key={edu.id}
                  className="flex items-start justify-between rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm"
                >
                  <div>
                    <div className="font-semibold text-slate-900">
                      {edu.degree} {edu.field ? `— ${edu.field}` : ""}
                    </div>
                    <div className="text-xs text-slate-600">
                      {edu.school || ""} {edu.year ? `(${edu.year})` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.deleteEducation(edu.id);
                      hydrate(await api.getProfile());
                    }}
                    className="text-red-500 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
            <form onSubmit={handleAddEducation} className="space-y-2 border-t border-slate-100 pt-3">
              <div className="grid gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  required
                  value={eduDegree}
                  onChange={(e) => setEduDegree(e.target.value)}
                  placeholder="Diplôme (ex. Licence)"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  type="text"
                  value={eduField}
                  onChange={(e) => setEduField(e.target.value)}
                  placeholder="Filière (ex. Comptabilité)"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  type="text"
                  value={eduSchool}
                  onChange={(e) => setEduSchool(e.target.value)}
                  placeholder="Établissement"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  type="number"
                  value={eduYear}
                  onChange={(e) => setEduYear(e.target.value)}
                  placeholder="Année"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <button
                type="submit"
                className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
              >
                <Plus className="h-3.5 w-3.5" /> Ajouter un diplôme
              </button>
            </form>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
