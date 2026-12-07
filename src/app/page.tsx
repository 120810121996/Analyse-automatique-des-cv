"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  ClipboardPaste,
  FileText,
  ImagePlus,
  Loader2,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { JobStatusBadge } from "@/components/StatusBadge";
import { useAuth } from "@/context/AuthContext";
import { api, ApiError } from "@/lib/api";
import type { FileStatusResponse, JobSummary } from "@/types/api";

export default function HomePage() {
  const router = useRouter();
  const { refreshUser } = useAuth();

  const [mode, setMode] = useState<"file" | "text">("file");
  const [rawText, setRawText] = useState("");
  const [uploading, setUploading] = useState(false);
  const [pollingMessage, setPollingMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [multiJobFile, setMultiJobFile] = useState<FileStatusResponse | null>(null);
  const [recentJobs, setRecentJobs] = useState<JobSummary[]>([]);

  const loadRecentJobs = useCallback(async () => {
    try {
      const jobs = await api.listJobs();
      setRecentJobs(jobs.slice(0, 6));
    } catch {
      // Ignoré au premier chargement
    }
  }, []);

  useEffect(() => {
    void loadRecentJobs();
  }, [loadRecentJobs]);

  const pollFileUntilDone = useCallback(
    async (fileId: string, fallbackJobId: string) => {
      setPollingMessage("Analyse du document par le VLM/routage PDF en cours…");
      for (let attempt = 0; attempt < 30; attempt++) {
        const status = await api.getFileStatus(fileId);
        if (status.status === "done") {
          await refreshUser();
          await loadRecentJobs();
          if (status.jobs.length > 1) {
            setMultiJobFile(status);
            setPollingMessage(null);
            return;
          }
          const targetId = status.jobs[0]?.job_id || fallbackJobId;
          router.push(`/jobs/${targetId}`);
          return;
        }
        if (status.status === "failed") {
          setError(status.error_message || "L'extraction de ce fichier a échoué.");
          setPollingMessage(null);
          return;
        }
        await new Promise((r) => setTimeout(r, 1500));
      }
      setPollingMessage("Traitement plus long que prévu. Consultez la page Mes Offres.");
    },
    [loadRecentJobs, refreshUser, router]
  );

  const handleFileUpload = useCallback(
    async (file: File) => {
      setError(null);
      setMultiJobFile(null);
      setUploading(true);
      try {
        const accepted = await api.uploadJobFile(file);
        if (accepted.deduplicated) {
          const st = await api.getFileStatus(accepted.file_id);
          if (st.jobs.length > 1) {
            setMultiJobFile(st);
            return;
          }
          router.push(`/jobs/${accepted.job_id}`);
          return;
        }
        await pollFileUntilDone(accepted.file_id, accepted.job_id);
      } catch (err) {
        setError(err instanceof ApiError ? err.detail : "Erreur lors de l'envoi du fichier.");
      } finally {
        setUploading(false);
      }
    },
    [pollFileUntilDone, router]
  );

  // Support du collage direct Ctrl+V depuis le presse-papiers (captures WhatsApp)
  useEffect(() => {
    function handlePaste(e: ClipboardEvent) {
      if (mode !== "file") return;
      const items = e.clipboardData?.items;
      if (!items) return;
      for (const item of items) {
        if (item.type.startsWith("image/")) {
          const file = item.getAsFile();
          if (file) {
            e.preventDefault();
            void handleFileUpload(file);
            break;
          }
        }
      }
    }
    window.addEventListener("paste", handlePaste);
    return () => window.removeEventListener("paste", handlePaste);
  }, [handleFileUpload, mode]);

  async function handleTextSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (rawText.trim().length < 20) {
      setError("Veuillez coller au moins 20 caractères d'annonce.");
      return;
    }
    setError(null);
    setUploading(true);
    setPollingMessage("Structuration du texte de l'offre…");
    try {
      const created = await api.submitJobText(rawText.trim());
      for (let attempt = 0; attempt < 20; attempt++) {
        const job = await api.getJob(created.job_id);
        if (job.status === "extracted" || job.status === "needs_review") {
          await refreshUser();
          router.push(`/jobs/${job.id}`);
          return;
        }
        if (job.status === "failed") {
          setError(job.error_message || "Échec de l'analyse du texte.");
          setPollingMessage(null);
          return;
        }
        await new Promise((r) => setTimeout(r, 1000));
      }
      router.push(`/jobs/${created.job_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Erreur lors de l'analyse du texte.");
      setPollingMessage(null);
    } finally {
      setUploading(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-8">
        {/* Hero */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">
                Analyser une offre d&apos;emploi
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                Déposez une capture WhatsApp/Facebook, un flyer ou un PDF (texte ou scanné), ou
                faites simplement <kbd className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">Ctrl+V</kbd>.
              </p>
            </div>
            <Link
              href="/profile"
              className="inline-flex items-center gap-2 self-start rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm font-medium text-emerald-800 hover:bg-emerald-100"
            >
              <Sparkles className="h-4 w-4" />
              Mettre à jour mon profil / CV
            </Link>
          </div>

          {/* Onglets */}
          <div className="mt-6 flex gap-2 border-b border-slate-200 pb-3">
            <button
              type="button"
              onClick={() => setMode("file")}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
                mode === "file"
                  ? "bg-emerald-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              <ImagePlus className="h-4 w-4" />
              Capture / Flyer / PDF
            </button>
            <button
              type="button"
              onClick={() => setMode("text")}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
                mode === "text"
                  ? "bg-emerald-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              <FileText className="h-4 w-4" />
              Coller du texte brut
            </button>
          </div>

          {error && (
            <div className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {pollingMessage && (
            <div className="mt-4 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-800">
              <Loader2 className="h-4 w-4 animate-spin shrink-0" />
              <span>{pollingMessage}</span>
            </div>
          )}

          {mode === "file" ? (
            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const dropped = e.dataTransfer.files?.[0];
                if (dropped) void handleFileUpload(dropped);
              }}
              className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/70 px-6 py-12 text-center transition hover:border-emerald-500 hover:bg-emerald-50/30"
            >
              <UploadCloud className="h-10 w-10 text-emerald-600" />
              <p className="mt-3 text-sm font-semibold text-slate-800">
                {uploading
                  ? "Envoi et extraction en cours…"
                  : "Cliquez pour choisir une image ou un PDF, ou glissez-déposez ici"}
              </p>
              <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
                <ClipboardPaste className="h-3.5 w-3.5" />
                Formats acceptés : PNG, JPEG, WEBP, PDF (max 5 Mo, jusqu&apos;à 10 pages) — ou Ctrl+V
              </p>
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp,.pdf,image/png,image/jpeg,image/webp,application/pdf"
                className="hidden"
                disabled={uploading}
                onChange={(e) => {
                  const chosen = e.target.files?.[0];
                  if (chosen) void handleFileUpload(chosen);
                }}
              />
            </label>
          ) : (
            <form onSubmit={handleTextSubmit} className="mt-4 space-y-3">
              <textarea
                rows={7}
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                placeholder="Collez ici le texte d'une annonce reçue sur WhatsApp, Facebook ou par e-mail…"
                className="w-full rounded-xl border border-slate-300 p-3 text-sm focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-200"
              />
              <button
                type="submit"
                disabled={uploading}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {uploading && <Loader2 className="h-4 w-4 animate-spin" />}
                Extraire et analyser l&apos;offre
              </button>
            </form>
          )}

          {/* Sélecteur multi-offres pour un PDF contenant plusieurs annonces */}
          {multiJobFile && (
            <div className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4">
              <h2 className="text-sm font-bold text-emerald-900">
                {multiJobFile.jobs.length} offres détectées dans ce PDF ({multiJobFile.pdf_kind})
              </h2>
              <p className="mt-0.5 text-xs text-emerald-800">
                Choisissez l&apos;offre à vérifier et à comparer avec votre profil :
              </p>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {multiJobFile.jobs.map((job) => (
                  <Link
                    key={job.job_id}
                    href={`/jobs/${job.job_id}`}
                    className="flex items-center justify-between rounded-lg border border-emerald-200 bg-white p-3 text-sm hover:border-emerald-500"
                  >
                    <div>
                      <div className="font-semibold text-slate-900">
                        {job.title || `Offre #${job.item_index + 1}`}
                      </div>
                      <div className="text-xs text-slate-500">
                        {job.employer || "Employeur non précisé"}{" "}
                        {job.location ? `• ${job.location}` : ""}
                      </div>
                    </div>
                    <ArrowRight className="h-4 w-4 text-emerald-600" />
                  </Link>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* Offres récentes */}
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900">Offres récemment analysées</h2>
            <Link href="/jobs" className="text-sm font-medium text-emerald-600 hover:underline">
              Voir toutes les offres →
            </Link>
          </div>

          {recentJobs.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
              Aucune offre analysée pour le moment. Téléversez votre première capture ci-dessus.
            </div>
          ) : (
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {recentJobs.map((job) => (
                <Link
                  key={job.id}
                  href={`/jobs/${job.id}`}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-emerald-400"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold text-slate-900 line-clamp-2">
                        {job.title || "Offre sans titre"}
                      </h3>
                      <JobStatusBadge status={job.status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      {job.employer || "Employeur non précisé"}
                      {job.location ? ` • ${job.location}` : ""}
                    </p>
                  </div>
                  <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
                    <span>{job.contract_type || job.source_type}</span>
                    {job.deadline && <span>Limite : {job.deadline}</span>}
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
