# JobMatch VLM — Frontend

Interface web **Next.js (App Router) + TypeScript + Tailwind CSS** pour l'analyse d'offres d'emploi (captures d'écran WhatsApp/Facebook, flyers, PDF texte ou scannés) et le matching explicable avec le profil candidat.

## Prérequis

- **Node.js** >= 20 (testé avec Node 24) et **npm**
- Le backend **FastAPI** démarré (par défaut sur `http://127.0.0.1:8000`)

## Installation et configuration

1. Installer les dépendances :
   ```powershell
   cd frontend
   npm install
   ```

2. Vérifier ou créer `.env.local` à partir de `.env.local.example` :
   ```env
   NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1
   ```

## Commandes disponibles

| Commande | Rôle |
|---|---|
| `npm run dev` | Démarre le serveur de développement sur `http://localhost:3000` |
| `npm run build` | Compile l'application Next.js pour la production |
| `npm run start` | Démarre le build de production sur le port `3000` |
| `npm run lint` | Exécute le linter Next.js |
| `npx tsc --noEmit` | Vérifie les types TypeScript |

## Parcours et pages

| Route | Fichier | Fonctionnalité |
|---|---|---|
| `/` | `src/app/page.tsx` | Upload d'image/PDF, collage direct `Ctrl+V`, soumission de texte brut, polling d'extraction, sélecteur multi-offres pour les PDF contenant plusieurs annonces, offres récentes |
| `/login` | `src/app/login/page.tsx` | Connexion par e-mail et mot de passe (JWT) |
| `/register` | `src/app/register/page.tsx` | Inscription avec consentement explicite au traitement des données |
| `/profile` | `src/app/profile/page.tsx` | Gestion du profil candidat, compétences, expériences, formations et import de CV (PDF/image) avec prévisualisation avant validation |
| `/jobs` | `src/app/jobs/page.tsx` | Liste des offres analysées, recherche par mot-clé/statut et suppression |
| `/jobs/[id]` | `src/app/jobs/[id]/page.tsx` | Aperçu côte-à-côte du document d'origine, formulaire de correction (`PATCH /jobs/{id}`), diagnostic de matching (verdict, critères objectifs, compétences validées/manquantes, conseils) et génération de lettre de motivation |
| `/applications` | `src/app/applications/page.tsx` | Tableau de suivi des candidatures et bandeau d'alertes pour les dates limites proches |
| `/account` | `src/app/account/page.tsx` | Informations du compte, export JSON complet et suppression définitive |

## Architecture du code

```text
frontend/
├── .env.local.example
├── next.config.ts
├── postcss.config.mjs
├── tailwind.config.ts
├── tsconfig.json
└── src/
    ├── app/
    │   ├── account/page.tsx
    │   ├── applications/page.tsx
    │   ├── jobs/
    │   │   ├── [id]/page.tsx
    │   │   └── page.tsx
    │   ├── login/page.tsx
    │   ├── profile/page.tsx
    │   ├── register/page.tsx
    │   ├── globals.css
    │   ├── layout.tsx
    │   └── page.tsx
    ├── components/
    │   ├── AppShell.tsx       # Barre de navigation, quota journalier et protection des routes privées
    │   └── StatusBadge.tsx    # Badges de statut d'extraction et de verdict (bon / partiel / faible)
    ├── context/
    │   └── AuthContext.tsx    # État utilisateur courant (/me) et déconnexion
    ├── lib/
    │   └── api.ts             # Client REST typé avec rafraîchissement automatique du JWT et chargement sécurisé des fichiers
    └── types/
        └── api.ts             # Interfaces TypeScript alignées sur les schémas Pydantic du backend
```

## Notes techniques

- **Aperçu sécurisé des fichiers** : les captures et PDF sont récupérés via `GET /api/v1/files/{id}/content` avec le jeton `Bearer` puis affichés via `URL.createObjectURL` (aucun accès public direct aux fichiers).
- **CORS** : si le frontend tourne sur une autre origine ou un autre port que `http://localhost:3000`, ajoute l'URL correspondante dans `CORS_ORIGINS` du fichier `api/.env`.
