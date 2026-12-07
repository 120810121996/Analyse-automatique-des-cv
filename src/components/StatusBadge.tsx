import React from "react";

const JOB_STATUS_STYLES: Record<string, { label: string; cls: string }> = {
  pending: { label: "En attente", cls: "bg-slate-100 text-slate-700" },
  processing: { label: "Analyse en cours", cls: "bg-amber-100 text-amber-800" },
  extracted: { label: "Extraite", cls: "bg-emerald-100 text-emerald-800" },
  needs_review: { label: "À vérifier", cls: "bg-orange-100 text-orange-800" },
  failed: { label: "Échec", cls: "bg-red-100 text-red-700" },
};

const VERDICT_STYLES: Record<string, { label: string; cls: string }> = {
  bon: { label: "Bon profil", cls: "bg-emerald-100 text-emerald-800 border-emerald-300" },
  partiel: { label: "Profil partiel", cls: "bg-amber-100 text-amber-800 border-amber-300" },
  faible: { label: "Profil faible", cls: "bg-red-100 text-red-800 border-red-300" },
};

export function JobStatusBadge({ status }: { status: string }) {
  const cfg = JOB_STATUS_STYLES[status] || { label: status, cls: "bg-slate-100 text-slate-700" };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}

export function VerdictBadge({ verdict }: { verdict: string | null }) {
  if (!verdict) return null;
  const cfg = VERDICT_STYLES[verdict] || { label: verdict, cls: "bg-slate-100 text-slate-700 border-slate-200" };
  return (
    <span className={`inline-flex items-center rounded-full border px-3 py-1 text-sm font-semibold ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}
