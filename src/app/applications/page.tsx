"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CalendarClock } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type { ApplicationOut, ApplicationStatus } from "@/types/api";

const STATUS_LABELS: Record<ApplicationStatus, string> = {
  to_apply: "À postuler",
  applied: "Envoyée",
  interview: "Entretien",
  offer: "Offre reçue",
  rejected: "Refusée",
  abandoned: "Abandonnée",
};

export default function ApplicationsPage() {
  const [apps, setApps] = useState<ApplicationOut[]>([]);
  const [deadlines, setDeadlines] = useState<ApplicationOut[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [allApps, soon] = await Promise.all([
        api.listApplications(),
        api.listDeadlines(14),
      ]);
      setApps(allApps);
      setDeadlines(soon);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleStatusChange(appId: string, newStatus: ApplicationStatus) {
    const updated = await api.updateApplication(appId, { status: newStatus });
    setApps((prev) => prev.map((a) => (a.id === appId ? updated : a)));
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900">Suivi des candidatures</h1>

        {deadlines.length > 0 && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4">
            <div className="flex items-center gap-2 text-sm font-bold text-amber-900">
              <CalendarClock className="h-4 w-4" />
              Échéances dans les 14 prochains jours ({deadlines.length})
            </div>
            <ul className="mt-2 space-y-1 text-xs text-amber-900">
              {deadlines.map((d) => (
                <li key={d.id}>
                  <Link href={`/jobs/${d.job_posting_id}`} className="font-semibold underline">
                    {d.job_title || "Offre"}
                  </Link>{" "}
                  ({d.employer || "Employeur"}) — Date limite : <strong>{d.deadline}</strong>
                </li>
              ))}
            </ul>
          </div>
        )}

        {loading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            Chargement…
          </div>
        ) : apps.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            Aucune candidature suivie pour le moment. Ouvrez une offre et cliquez sur &laquo; Suivre
            cette candidature &raquo;.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Poste / Employeur</th>
                  <th className="px-4 py-3">Lieu</th>
                  <th className="px-4 py-3">Date limite</th>
                  <th className="px-4 py-3">Statut</th>
                  <th className="px-4 py-3">Envoyée le</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {apps.map((app) => (
                  <tr key={app.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <Link
                        href={`/jobs/${app.job_posting_id}`}
                        className="font-semibold text-slate-900 hover:text-emerald-700"
                      >
                        {app.job_title || "Offre"}
                      </Link>
                      <div className="text-xs text-slate-500">{app.employer || "—"}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{app.location || "—"}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{app.deadline || "—"}</td>
                    <td className="px-4 py-3">
                      <select
                        value={app.status}
                        onChange={(e) =>
                          void handleStatusChange(app.id, e.target.value as ApplicationStatus)
                        }
                        className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-medium"
                      >
                        {Object.entries(STATUS_LABELS).map(([k, label]) => (
                          <option key={k} value={k}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{app.applied_at || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppShell>
  );
}
