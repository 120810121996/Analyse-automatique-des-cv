"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Search, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { JobStatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { JobSummary } from "@/types/api";

export default function JobsListPage() {
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.listJobs({
        q: q.trim() || undefined,
        status: statusFilter || undefined,
      });
      setJobs(data);
    } finally {
      setLoading(false);
    }
  }, [q, statusFilter]);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  async function handleDelete(jobId: string) {
    await api.deleteJob(jobId);
    setJobs((prev) => prev.filter((j) => j.id !== jobId));
  }

  return (
    <AppShell>
      <div className="space-y-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h1 className="text-2xl font-bold text-slate-900">Mes offres analysées</h1>
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
          >
            + Nouvelle offre
          </Link>
        </div>

        <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Rechercher par titre, entreprise, ville…"
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-emerald-500 focus:outline-none"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
          >
            <option value="">Tous les statuts</option>
            <option value="extracted">Extraite</option>
            <option value="needs_review">À vérifier</option>
            <option value="processing">En cours</option>
            <option value="failed">Échec</option>
          </select>
        </div>

        {loading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            Chargement…
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            Aucune offre trouvée.
          </div>
        ) : (
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <ul className="divide-y divide-slate-100">
              {jobs.map((job) => (
                <li
                  key={job.id}
                  className="flex flex-col gap-3 p-4 hover:bg-slate-50 sm:flex-row sm:items-center sm:justify-between"
                >
                  <Link href={`/jobs/${job.id}`} className="flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">
                        {job.title || "Offre sans titre"}
                      </span>
                      <JobStatusBadge status={job.status} />
                    </div>
                    <div className="mt-1 text-xs text-slate-600">
                      {job.employer || "Employeur inconnu"}
                      {job.location ? ` • ${job.location}` : ""}
                      {job.contract_type ? ` • ${job.contract_type}` : ""}
                      {job.deadline ? ` • Date limite : ${job.deadline}` : ""}
                    </div>
                  </Link>
                  <div className="flex items-center gap-2">
                    <Link
                      href={`/jobs/${job.id}`}
                      className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      Ouvrir
                    </Link>
                    <button
                      type="button"
                      onClick={() => void handleDelete(job.id)}
                      title="Supprimer l'offre"
                      className="rounded-lg border border-red-100 p-1.5 text-red-600 hover:bg-red-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </AppShell>
  );
}
