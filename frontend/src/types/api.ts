export type Language = "en" | "ta";
export type VerdictKey = "likely_credible" | "potentially_misleading" | "likely_false" | "unverified";

export interface UserPublic {
  id: string;
  name: string;
  email: string;
  role: "user" | "admin";
  status: "active" | "suspended";
  preferred_language: Language;
  email_verified: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserPublic;
}

export interface AnalysisQueuedResponse {
  id: string;
  status: string;
  duplicate_of?: string | null;
  guest_token?: string | null;
  poll_url: string;
}

export interface StageDetail {
  number: number;
  key: string;
  status: string;
  duration_ms: number;
  summary: string;
}

export interface EvidenceOut {
  id: string;
  provider: string;
  source_name: string;
  source_category: string;
  url: string;
  title: string;
  excerpt: string;
  stance: "supports" | "contradicts" | "unrelated";
  similarity: number;
  is_mock: boolean;
  published_at?: string | null;
  retrieved_at: string;
}

export interface ClaimOut {
  id: string;
  claim_text: string;
  claim_order: number;
  check_worthiness: number;
  status: "supported" | "contradicted" | "mixed" | "unverified";
  evidence: EvidenceOut[];
}

export interface AnalysisReport {
  id: string;
  status: "queued" | "processing" | "completed" | "partial" | "failed" | "cancelled";
  progress: {
    current_stage: number;
    total_stages: number;
    stages: StageDetail[];
  };
  submission: {
    input_type: "headline" | "text" | "url" | "file";
    title?: string | null;
    url?: string | null;
    publisher?: string | null;
    author?: string | null;
    published_at?: string | null;
    language: string;
    is_recirculated: boolean;
  };
  verdict?: VerdictKey | null;
  verdict_label?: string | null;
  model_confidence?: number | null;
  confidence_note: string;
  tags: string[];
  explanation?: string | null;
  missing_evidence: string[];
  sources_unavailable: string[];
  claims: ClaimOut[];
  disclaimer: string;
  analyzed_at?: string | null;
  created_at: string;
}

export interface AnalysisListItem {
  id: string;
  title?: string | null;
  input_type: string;
  language: string;
  status: string;
  verdict?: VerdictKey | null;
  verdict_label?: string | null;
  model_confidence?: number | null;
  tags: string[];
  created_at: string;
  completed_at?: string | null;
}

export interface PaginatedAnalyses {
  items: AnalysisListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface DashboardData {
  total_analyses: number;
  by_verdict: Record<VerdictKey, number>;
  by_language: Record<string, number>;
  activity_30d: { date: string; count: number }[];
  recent_analyses: AnalysisListItem[];
}
