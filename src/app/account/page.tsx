"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Download, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/context/AuthContext";
import { api, ApiError } from "@/lib/api";

export default function AccountPage() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleExport() {
    setError(null);
    setBusy(true);
    try {
      const data = await api.exportAccount();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `jobmatch-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Erreur lors de l'export.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteAccount() {
    setError(null);
    setBusy(true);
    try {
      await api.deleteAccount();
      logout();
      router.replace("/register");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Erreur lors de la suppression.");
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-2xl space-y-6">
        <h1 className="text-2xl font-bold text-slate-900">Compte & Données personnelles</h1>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Informations du compte</h2>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-slate-500">E-mail</dt>
              <dd className="font-medium text-slate-900">{user?.email}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Plan</dt>
              <dd className="font-medium uppercase text-slate-900">{user?.plan}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Consentement enregistré</dt>
              <dd className="text-slate-700">
                {user?.consent_at ? new Date(user.consent_at).toLocaleString("fr-FR") : "—"}
              </dd>
            </div>
          </dl>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Exporter mes données</h2>
          <p className="mt-1 text-sm text-slate-600">
            Téléchargez l&apos;ensemble de votre profil, vos offres analysées, matchings et
            candidatures au format JSON.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleExport()}
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Download className="h-4 w-4" />
            Télécharger mes données (.json)
          </button>
        </section>

        <section className="rounded-2xl border border-red-200 bg-red-50/40 p-6">
          <h2 className="text-base font-bold text-red-800">Supprimer définitivement mon compte</h2>
          <p className="mt-1 text-sm text-red-700">
            Cette action supprime immédiatement votre profil, vos CV, vos images d&apos;offres et
            l&apos;historique de vos candidatures.
          </p>
          {!confirmDelete ? (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="mt-4 inline-flex items-center gap-2 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-50"
            >
              <Trash2 className="h-4 w-4" />
              Supprimer mon compte
            </button>
          ) : (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleDeleteAccount()}
                className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                Confirmer la suppression définitive
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700"
              >
                Annuler
              </button>
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
