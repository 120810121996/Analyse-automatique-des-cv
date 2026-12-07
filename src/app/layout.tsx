import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";

export const metadata: Metadata = {
  title: "JobMatch VLM — Analyse d'offres & matching CV",
  description:
    "Analysez vos captures d'offres WhatsApp, flyers et PDF, vérifiez votre compatibilité et adaptez votre candidature.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
