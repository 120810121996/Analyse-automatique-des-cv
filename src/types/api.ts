export type LanguageCode = "fr" | "en";
export type SkillLevel = "debutant" | "intermediaire" | "avance";
export type ContractType = "CDI" | "CDD" | "stage" | "freelance" | "concours" | "autre";
export type ApplicationStatus =
  | "to_apply"
  | "applied"
  | "interview"
  | "offer"
  | "rejected"
  | "abandoned";

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserMe {
  id: string;
  email: string;
  full_name: string | null;
  phone: string | null;
  language: LanguageCode;
  plan: "free" | "premium";
  consent_at: string;
  created_at: string;
  remaining_daily_quota: number | null;
}

export interface LanguageItem {
  lang: string;
  level: string | null;
}

export interface SkillItem {
  name: string;
  level: SkillLevel | null;
}

export interface ExperienceItem {
  id: string;
  title: string;
  company: string | null;
  start_date: string | null;
  end_date: string | null;
  description: string | null;
}

export interface EducationItem {
  id: string;
  degree: string;
  field: string | null;
  school: string | null;
  year: number | null;
}

export interface Profile {
  id: string;
  user_id: string;
  headline: string | null;
  summary: string | null;
  city: string | null;
  region: string | null;
  years_experience: number | null;
  highest_degree: string | null;
  languages: LanguageItem[];
  mobility: boolean;
  salary_expectation: number | null;
  version: number;
  updated_at: string;
  experiences: ExperienceItem[];
  education: EducationItem[];
  skills: SkillItem[];
}

export interface CVImportDraft {
  headline: string | null;
  summary: string | null;
  city: string | null;
  region: string | null;
  years_experience: number | null;
  highest_degree: string | null;
  languages: LanguageItem[];
  skills: SkillItem[];
  experiences: Omit<ExperienceItem, "id">[];
  education: Omit<EducationItem, "id">[];
  raw_text: string;
}

export interface CVImportResponse {
  file_id: string;
  applied: boolean;
  draft: CVImportDraft;
  profile: Profile | null;
}

export interface ContactInfo {
  email: string | null;
  phone: string | null;
  address: string | null;
}

export interface JobSummary {
  id: string;
  job_id: string;
  file_id: string | null;
  source_type: string;
  source_pages: number[] | null;
  item_index: number;
  status: string;
  title: string | null;
  employer: string | null;
  location: string | null;
  contract_type: string | null;
  deadline: string | null;
  confidence: number | null;
  created_at: string;
}

export interface JobOut {
  id: string;
  user_id: string;
  file_id: string | null;
  source_type: string;
  source_pages: number[] | null;
  item_index: number;
  status: string;
  title: string | null;
  employer: string | null;
  location: string | null;
  contract_type: ContractType | null;
  min_degree: string | null;
  min_experience_years: number | null;
  languages_required: string[];
  missions: string[];
  requirements: string[];
  skills: string[];
  deadline: string | null;
  contact: ContactInfo;
  apply_instructions: string | null;
  raw_text: string | null;
  confidence: number | null;
  model_version: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface UploadAcceptedResponse {
  file_id: string;
  job_id: string;
  status: string;
  mime_type: string;
  deduplicated: boolean;
}

export interface FileStatusResponse {
  file_id: string;
  kind: string;
  mime_type: string;
  size_bytes: number;
  page_count: number | null;
  pdf_kind: "text" | "scanned" | "mixed" | null;
  status: "pending" | "processing" | "done" | "failed";
  error_message: string | null;
  created_at: string;
  jobs: JobSummary[];
}

export interface HardCheck {
  criterion: string;
  required: string;
  have: string;
  ok: boolean;
}

export interface SkillMatch {
  skill: string;
  evidence: string;
}

export interface MatchOut {
  id: string;
  job_posting_id: string;
  profile_version: number;
  status: "pending" | "done" | "failed";
  verdict: "bon" | "partiel" | "faible" | null;
  score: number | null;
  hard_checks: HardCheck[];
  skills_matched: SkillMatch[];
  skills_missing: string[];
  strengths: string[];
  gaps: string[];
  advice: string[];
  llm_model: string | null;
  error_message: string | null;
  created_at: string;
}

export interface GeneratedDocument {
  id: string;
  job_posting_id: string;
  kind: "cover_letter" | "cv_tips";
  content: string;
  created_at: string;
}

export interface ApplicationOut {
  id: string;
  user_id: string;
  job_posting_id: string;
  status: ApplicationStatus;
  applied_at: string | null;
  notes: string | null;
  updated_at: string;
  job_title: string | null;
  employer: string | null;
  location: string | null;
  deadline: string | null;
}
