"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  BookmarkPlus,
  CheckCircle2,
  Copy,
  FileCheck2,
  Loader2,
  Save,
  Sparkles,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { JobStatusBadge, VerdictBadge } from "@/components/StatusBadge";
import { api, ApiError } from "@/lib/api";
import type { ContractType, GeneratedDocument, JobOut, MatchOut } from "@/types/api";

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const jobId = params.id;

  const [job, setJob] = useState<JobOut | null>(null);
  const [match, setMatch] = useState<MatchOut | null>(null);
  const [docs, setDocs] = useState<GeneratedDocument[]>([]);
  const [preview, setPreview] = useState<{ url: string; mimeType: string } | null>(null);

  // Champs éditables (vérification humaine)
  const [title, setTitle] = useState("");
  const [employer, setEmployer] = useState("");
  const [location, setLocation] = useState("");
  const [contractType, setContractType] = useState<ContractType | "">("");
  const [minDegree, setMinDegree] = useState("");
  const [minExp, setMinExp] = useState("");
  const [deadline, setDeadline] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [languagesText, setLanguagesText] = useState("");
  const [applyInstructions, setApplyInstructions] = useState("");

  const [saving, setSaving] = useState(false);
  const [matching, setMatching] = useState(false);
  const [generatingDoc, setGeneratingDoc] = useState(false);
  const [tone, setTone] = useState<"formel" | "dynamique" | "sobre">("formel");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const populateForm = useCallback((j: JobOut) => {
    setTitle(j.title || "");
    setEmployer(j.employer || "");
    setLocation(j.location || "");
    setContractType(j.contract_type || "");
    setMinDegree(j.min_degree || "");
    setMinExp(j.min_experience_years !== null ? String(j.min_experience_years) : "");
    setDeadline(j.deadline || "");
    setSkillsText(j.skills.join(", "));
    setLanguagesText(j.languages_required.join(", "));
    setApplyInstructions(j.apply_instructions || "");
  }, []);

  useEffect(() => {
    let active = true;
    let objectUrlToRevoke: string | null = null;

    async function load() {
      try {
        const j = await api.getJob(jobId);
        if (!active) return;
        setJob(j);
        populateForm(j);

        if (j.file_id) {
          try {
            const p = await api.fetchFileBlobUrl(j.file_id);
            if (active) {
              objectUrlToRevoke = p.url;
              setPreview(p);
            }
          } catch {
            // Aperçu optionnel
          }
        }

        try {
          const m = await api.getMatch(jobId);
          if (active) setMatch(m);
        } catch {
          // Pas encore de match
        }

        try {
          const existingDocs = await api.listJobDocuments(jobId);
          if (active) setDocs(existingDocs);
        } catch {
          // Aucun document
        }
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.detail : "Offre introuvable.");
      }
    }

    void load();
    return () => {
      active = false;
      if (objectUrlToRevoke) URL.revokeObjectURL(objectUrlToRevoke);
    };
  }, [jobId, populateForm]);

  async function handleSaveCorrections(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await api.patchJob(jobId, {
        title: title.trim() || null,
        employer: employer.trim() || null,
        location: location.trim() || null,
        contract_type: contractType || null,
        min_degree: minDegree.trim() || null,
        min_experience_years: minExp ? Number(minExp) : null,
        deadline: deadline || null,
        skills: skillsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        languages_required: languagesText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        apply_instructions: applyInstructions.trim() || null,
      });
      setJob(updated);
      populateForm(updated);
      setFeedback("Corrections enregistrées. Le matching utilisera ces valeurs vérifiées.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Erreur lors de la sauvegarde.");
    } finally {
      setSaving(false);
    }
  }

  async function handleRunMatch(force = false) {
    setMatching(true);
    setError(null);
    setFeedback(null);
    try {
      let current = await api.triggerMatch(jobId, force);
      setMatch(current);
      for (let i = 0; i < 20 && current.status === "pending"; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        current = await api.getMatch(jobId);
        setMatch(current);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Impossible de lancer le matching.");
    } finally {
      setMatching(false);
    }
  }

  async function handleGenerateCoverLetter() {
    setGeneratingDoc(true);
    setError(null);
    try {
      const created = await api.createCoverLetter(jobId, tone);
      setDocs((prev) => [...created, ...prev]);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Erreur de génération.");
    } finally {
      setGeneratingDoc(false);
    }
  }

  async function handleTrackApplication() {
    setError(null);
    setFeedback(null);
    try {
      await api.createApplication({ job_posting_id: jobId, status: "to_apply" });
      setFeedback("Offre ajoutée à votre suivi de candidatures.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Impossible d'ajouter au suivi.");
    }
  }

  if (!job && !error) {
    return (
      <AppShell>
        <div className="py-12 text-center text-sm text-slate-500">Chargement de l&apos;offre…</div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      {error && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}
      {feedback && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {feedback}
        </div>
      )}

      {job && (
        <div className="space-y-6">
          {/* En-tête */}
          <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-bold text-slate-900">
                  {job.title || "Offre à vérifier"}
                </h1>
                <JobStatusBadge status={job.status} />
                {job.source_pages && job.source_pages.length > 0 && (
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                    Page(s) : {job.source_pages.join(", ")}
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm text-slate-600">
                {job.employer || "Employeur non précisé"}
                {job.location ? ` • ${job.location}` : ""}
                {job.confidence !== null ? ` • Confiance VLM : ${Math.round(job.confidence * 100)}%` : ""}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void handleTrackApplication()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <BookmarkPlus className="h-4 w-4" />
                Suivre cette candidature
              </button>
              <button
                type="button"
                disabled={matching}
                onClick={() => void handleRunMatch(Boolean(match))}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {matching ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Sparkles className="h-4 w-4" />
                )}
                {match ? "Recalculer le matching" : "Analyser mon matching"}
              </button>
            </div>
          </div>

          {/* Vérification côte-à-côte */}
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Document source */}
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-slate-800">Document d&apos;origine</h2>
              {preview ? (
                preview.mimeType === "application/pdf" ? (
                  <iframe
                    src={preview.url}
                    title="Aperçu PDF de l'offre"
                    className="h-[520px] w-full rounded-lg border border-slate-200"
                  />
                ) : (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={preview.url}
                    alt="Capture de l'offre d'emploi"
                    className="max-h-[520px] w-full rounded-lg border border-slate-200 object-contain bg-slate-50"
                  />
                )
              ) : (
                <pre className="max-h-[520px] overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                  {job.raw_text || "Aucun aperçu disponible."}
                </pre>
              )}
            </div>

            {/* Formulaire d'extraction éditable */}
            <form
              onSubmit={handleSaveCorrections}
              className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-800">
                  Champs extraits (modifiables avant matching)
                </h2>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  {saving ? "Enregistrement…" : "Enregistrer"}
                </button>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Intitulé du poste</label>
                  <input
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Employeur</label>
                  <input
                    type="text"
                    value={employer}
                    onChange={(e) => setEmployer(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Ville / Lieu</label>
                  <input
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Type de contrat</label>
                  <select
                    value={contractType}
                    onChange={(e) => setContractType(e.target.value as ContractType | "")}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Non précisé</option>
                    <option value="CDI">CDI</option>
                    <option value="CDD">CDD</option>
                    <option value="stage">Stage</option>
                    <option value="freelance">Freelance</option>
                    <option value="concours">Concours</option>
                    <option value="autre">Autre</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Diplôme minimum</label>
                  <input
                    type="text"
                    value={minDegree}
                    onChange={(e) => setMinDegree(e.target.value)}
                    placeholder="Ex. Licence, BTS, Master"
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Expérience min. (ans)</label>
                  <input
                    type="number"
                    step="0.5"
                    min="0"
                    value={minExp}
                    onChange={(e) => setMinExp(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Langues requises (virgules)</label>
                  <input
                    type="text"
                    value={languagesText}
                    onChange={(e) => setLanguagesText(e.target.value)}
                    placeholder="fr, en"
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Date limite</label>
                  <input
                    type="date"
                    value={deadline}
                    onChange={(e) => setDeadline(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  Compétences extraites (séparées par des virgules)
                </label>
                <input
                  type="text"
                  value={skillsText}
                  onChange={(e) => setSkillsText(e.target.value)}
                  placeholder="Excel, Sage, Comptabilité"
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">
                  Instructions pour postuler
                </label>
                <textarea
                  rows={2}
                  value={applyInstructions}
                  onChange={(e) => setApplyInstructions(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
            </form>
          </div>

          {/* Résultat du matching */}
          {match && (
            <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <h2 className="text-lg font-bold text-slate-900">Diagnostic de compatibilité</h2>
                  <VerdictBadge verdict={match.verdict} />
                </div>
                {match.score !== null && (
                  <div className="text-sm font-semibold text-slate-700">
                    Indice de correspondance : <span className="text-lg text-emerald-700">{match.score}%</span>{" "}
                    <span className="text-xs font-normal text-slate-500">
                      (profil v{match.profile_version})
                    </span>
                  </div>
                )}
              </div>

              {match.status === "pending" ? (
                <div className="flex items-center gap-2 text-sm text-amber-700">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Calcul du matching en cours…
                </div>
              ) : (
                <>
                  {/* Règles dures */}
                  {match.hard_checks.length > 0 && (
                    <div>
                      <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                        Critères objectifs
                      </h3>
                      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                        {match.hard_checks.map((hc) => (
                          <div
                            key={hc.criterion}
                            className={`rounded-xl border p-3 text-xs ${
                              hc.ok
                                ? "border-emerald-200 bg-emerald-50/50"
                                : "border-red-200 bg-red-50/50"
                            }`}
                          >
                            <div className="flex items-center justify-between font-semibold text-slate-800">
                              <span className="capitalize">{hc.criterion}</span>
                              {hc.ok ? (
                                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                              ) : (
                                <XCircle className="h-4 w-4 text-red-600" />
                              )}
                            </div>
                            <div className="mt-1 text-slate-600">Exigé : {hc.required}</div>
                            <div className="text-slate-800">Votre profil : {hc.have}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Compétences acquises vs manquantes */}
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="rounded-xl border border-slate-200 p-4">
                      <h3 className="mb-2 text-sm font-bold text-emerald-800">
                        Compétences validées ({match.skills_matched.length})
                      </h3>
                      {match.skills_matched.length === 0 ? (
                        <p className="text-xs text-slate-500">Aucune correspondance directe détectée.</p>
                      ) : (
                        <ul className="space-y-1.5 text-xs">
                          {match.skills_matched.map((sm) => (
                            <li key={sm.skill} className="rounded bg-emerald-50 px-2.5 py-1.5">
                              <span className="font-semibold text-emerald-900">{sm.skill}</span>
                              <span className="block text-emerald-700">{sm.evidence}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>

                    <div className="rounded-xl border border-slate-200 p-4">
                      <h3 className="mb-2 text-sm font-bold text-orange-800">
                        Compétences manquantes ({match.skills_missing.length})
                      </h3>
                      {match.skills_missing.length === 0 ? (
                        <p className="text-xs text-slate-500">Toutes les compétences identifiées sont couvertes.</p>
                      ) : (
                        <div className="flex flex-wrap gap-1.5">
                          {match.skills_missing.map((sk) => (
                            <span
                              key={sk}
                              className="rounded-full border border-orange-200 bg-orange-50 px-2.5 py-1 text-xs font-medium text-orange-800"
                            >
                              {sk}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Points forts / Écarts / Conseils */}
                  <div className="grid gap-4 md:grid-cols-3">
                    <div className="rounded-xl bg-slate-50 p-4">
                      <h3 className="mb-2 text-xs font-bold uppercase text-slate-600">Points forts</h3>
                      <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700">
                        {match.strengths.map((s, idx) => (
                          <li key={idx}>{s}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-4">
                      <h3 className="mb-2 text-xs font-bold uppercase text-slate-600">Points d&apos;attention</h3>
                      <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700">
                        {match.gaps.map((g, idx) => (
                          <li key={idx}>{g}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-xl bg-emerald-50/70 p-4">
                      <h3 className="mb-2 text-xs font-bold uppercase text-emerald-800">Conseils CV</h3>
                      <ul className="list-disc space-y-1 pl-4 text-xs text-emerald-900">
                        {match.advice.map((a, idx) => (
                          <li key={idx}>{a}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </>
              )}
            </section>
          )}

          {/* Lettre de motivation et conseils d'adaptation */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  Lettre de motivation & adaptation du CV
                </h2>
                <p className="text-xs text-slate-600">
                  Générée uniquement à partir des faits présents dans votre profil.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={tone}
                  onChange={(e) => setTone(e.target.value as "formel" | "dynamique" | "sobre")}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="formel">Ton formel</option>
                  <option value="dynamique">Ton dynamique</option>
                  <option value="sobre">Ton sobre</option>
                </select>
                <button
                  type="button"
                  disabled={generatingDoc}
                  onClick={() => void handleGenerateCoverLetter()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  <FileCheck2 className="h-4 w-4" />
                  {generatingDoc ? "Génération…" : "Générer lettre + conseils"}
                </button>
              </div>
            </div>

            {docs.length > 0 && (
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                {docs.map((doc) => (
                  <div key={doc.id} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-xs font-bold uppercase text-slate-700">
                        {doc.kind === "cover_letter" ? "Lettre de motivation" : "Conseils d'adaptation CV"}
                      </span>
                      <button
                        type="button"
                        onClick={() => void navigator.clipboard.writeText(doc.content)}
                        className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Copy className="h-3 w-3" />
                        Copier
                      </button>
                    </div>
                    <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-800">
                      {doc.content}
                    </pre>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </AppShell>
  );
}
