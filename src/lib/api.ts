import type {
  ApplicationOut,
  ApplicationStatus,
  CVImportResponse,
  EducationItem,
  ExperienceItem,
  FileStatusResponse,
  GeneratedDocument,
  JobOut,
  JobSummary,
  MatchOut,
  Profile,
  SkillItem,
  TokenResponse,
  UploadAcceptedResponse,
  UserMe,
} from "@/types/api";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000/api/v1";

const ACCESS_KEY = "jobmatch_access_token";
const REFRESH_KEY = "jobmatch_refresh_token";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredTokens(): { access: string | null; refresh: string | null } {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: localStorage.getItem(ACCESS_KEY),
    refresh: localStorage.getItem(REFRESH_KEY),
  };
}

export function storeTokens(tokens: TokenResponse): void {
  localStorage.setItem(ACCESS_KEY, tokens.access_token);
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

async function tryRefreshToken(): Promise<string | null> {
  const { refresh } = getStoredTokens();
  if (!refresh) return null;

  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearTokens();
    return null;
  }
  const tokens: TokenResponse = await res.json();
  storeTokens(tokens);
  return tokens.access_token;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const { access } = getStoredTokens();
  const headers = new Headers(init.headers || {});
  if (access && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${access}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });

  if (res.status === 401 && retry) {
    const newAccess = await tryRefreshToken();
    if (newAccess) {
      headers.set("Authorization", `Bearer ${newAccess}`);
      const retried = await fetch(`${API_BASE}${path}`, { ...init, headers });
      if (retried.ok) {
        if (retried.status === 204) return undefined as T;
        return retried.json() as Promise<T>;
      }
    }
  }

  if (!res.ok) {
    let detail = `Erreur HTTP ${res.status}`;
    try {
      const payload = await res.json();
      if (payload?.detail) {
        detail = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail);
      }
    } catch {
      // Ignore parse failure
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  async register(body: {
    email: string;
    password: string;
    full_name?: string;
    phone?: string;
    language: "fr" | "en";
    consent: boolean;
  }): Promise<TokenResponse> {
    const tokens = await request<TokenResponse>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(body) },
      false
    );
    storeTokens(tokens);
    return tokens;
  },

  async login(email: string, password: string): Promise<TokenResponse> {
    const tokens = await request<TokenResponse>(
      "/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false
    );
    storeTokens(tokens);
    return tokens;
  },

  me(): Promise<UserMe> {
    return request<UserMe>("/me");
  },

  // Profil
  getProfile(): Promise<Profile> {
    return request<Profile>("/profile");
  },

  updateProfile(body: {
    headline: string | null;
    summary: string | null;
    city: string | null;
    region: string | null;
    years_experience: number | null;
    highest_degree: string | null;
    languages: { lang: string; level: string | null }[];
    mobility: boolean;
    salary_expectation: number | null;
  }): Promise<Profile> {
    return request<Profile>("/profile", { method: "PUT", body: JSON.stringify(body) });
  },

  importCv(file: File, apply = false): Promise<CVImportResponse> {
    const form = new FormData();
    form.append("file", file);
    return request<CVImportResponse>(`/profile/import-cv?apply=${apply}`, {
      method: "POST",
      body: form,
    });
  },

  addExperience(body: Omit<ExperienceItem, "id">): Promise<ExperienceItem> {
    return request<ExperienceItem>("/profile/experiences", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  deleteExperience(id: string): Promise<void> {
    return request<void>(`/profile/experiences/${id}`, { method: "DELETE" });
  },

  addEducation(body: Omit<EducationItem, "id">): Promise<EducationItem> {
    return request<EducationItem>("/profile/education", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  deleteEducation(id: string): Promise<void> {
    return request<void>(`/profile/education/${id}`, { method: "DELETE" });
  },

  replaceSkills(skills: SkillItem[]): Promise<SkillItem[]> {
    return request<SkillItem[]>("/profile/skills", {
      method: "PUT",
      body: JSON.stringify({ skills }),
    });
  },

  // Offres & Fichiers
  uploadJobFile(file: File): Promise<UploadAcceptedResponse> {
    const form = new FormData();
    form.append("file", file);
    return request<UploadAcceptedResponse>("/jobs/upload", { method: "POST", body: form });
  },

  submitJobText(raw_text: string): Promise<JobSummary> {
    return request<JobSummary>("/jobs/text", {
      method: "POST",
      body: JSON.stringify({ raw_text }),
    });
  },

  listJobs(params?: { status?: string; q?: string; deadline_before?: string }): Promise<JobSummary[]> {
    const query = new URLSearchParams();
    if (params?.status) query.set("status", params.status);
    if (params?.q) query.set("q", params.q);
    if (params?.deadline_before) query.set("deadline_before", params.deadline_before);
    const qs = query.toString();
    return request<JobSummary[]>(`/jobs${qs ? `?${qs}` : ""}`);
  },

  getJob(jobId: string): Promise<JobOut> {
    return request<JobOut>(`/jobs/${jobId}`);
  },

  patchJob(jobId: string, body: Partial<JobOut>): Promise<JobOut> {
    return request<JobOut>(`/jobs/${jobId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  deleteJob(jobId: string): Promise<void> {
    return request<void>(`/jobs/${jobId}`, { method: "DELETE" });
  },

  getFileStatus(fileId: string): Promise<FileStatusResponse> {
    return request<FileStatusResponse>(`/files/${fileId}`);
  },

  async fetchFileBlobUrl(fileId: string): Promise<{ url: string; mimeType: string }> {
    const { access } = getStoredTokens();
    const res = await fetch(`${API_BASE}/files/${fileId}/content`, {
      headers: access ? { Authorization: `Bearer ${access}` } : {},
    });
    if (!res.ok) {
      throw new ApiError(res.status, "Impossible de charger l'aperçu du fichier.");
    }
    const blob = await res.blob();
    return { url: URL.createObjectURL(blob), mimeType: blob.type };
  },

  // Matching & Documents
  triggerMatch(jobId: string, force = false): Promise<MatchOut> {
    return request<MatchOut>(`/jobs/${jobId}/match?force=${force}`, { method: "POST" });
  },

  getMatch(jobId: string): Promise<MatchOut> {
    return request<MatchOut>(`/jobs/${jobId}/match`);
  },

  createCoverLetter(
    jobId: string,
    tone: "formel" | "dynamique" | "sobre" = "formel"
  ): Promise<GeneratedDocument[]> {
    return request<GeneratedDocument[]>(`/jobs/${jobId}/cover-letter?tone=${tone}`, {
      method: "POST",
      body: JSON.stringify({ tone, include_cv_tips: true }),
    });
  },

  listJobDocuments(jobId: string): Promise<GeneratedDocument[]> {
    return request<GeneratedDocument[]>(`/jobs/${jobId}/documents`);
  },

  // Candidatures
  createApplication(body: {
    job_posting_id: string;
    status?: ApplicationStatus;
    notes?: string;
  }): Promise<ApplicationOut> {
    return request<ApplicationOut>("/applications", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  updateApplication(
    id: string,
    body: { status?: ApplicationStatus; applied_at?: string | null; notes?: string | null }
  ): Promise<ApplicationOut> {
    return request<ApplicationOut>(`/applications/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  listApplications(status?: string): Promise<ApplicationOut[]> {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<ApplicationOut[]>(`/applications${qs}`);
  },

  listDeadlines(days = 14): Promise<ApplicationOut[]> {
    return request<ApplicationOut[]>(`/applications/deadlines?days=${days}`);
  },

  // Compte
  exportAccount(): Promise<Record<string, unknown>> {
    return request<Record<string, unknown>>("/account/export");
  },

  deleteAccount(): Promise<void> {
    return request<void>("/account", { method: "DELETE" });
  },
};
