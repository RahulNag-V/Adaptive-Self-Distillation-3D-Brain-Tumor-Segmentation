export type OperatingMode = "brain_knowledge" | "patient_report";

export type AudienceLevel =
  | "auto"
  | "simple"
  | "educational"
  | "technical"
  | "clinical_terminology";

export type ResponseLanguageCode = "en" | "kn" | "ta" | "te";

export type ServiceStatus = "online" | "limited" | "unavailable";

export type ProviderName =
  | "gemini"
  | "groq"
  | "local_fallback"
  | "deterministic_local";

export interface CitationSource {
  source_id: string;
  title: string;
  organization: string;
  url: string;
  publication_date?: string | null;
  relevance_score?: number | null;
}

export type RichBlockType =
  | "text"
  | "measurement_table"
  | "report_summary_card"
  | "anatomical_region"
  | "uncertainty_notice"
  | "navigation_action";

export interface RichContentBlock {
  type: RichBlockType;
  title?: string | null;
  data: Record<string, any>;
}

export interface ChatResponse {
  session_id: string;
  mode: OperatingMode;
  provider: ProviderName;
  fallback_active: boolean;
  language: string;
  language_persisted?: boolean;
  answer_markdown: string;
  blocks: RichContentBlock[];
  citations: CitationSource[];
  suggested_followups: string[];
  disclaimer?: string | null;
  uncertainty_flags: string[];
  truncated?: boolean;
  service_status?: ServiceStatus;
}

export interface SuggestionsResponse {
  mode: OperatingMode;
  case_id?: string | null;
  greeting: string;
  suggestions: string[];
}

export interface SyntheticCaseSummary {
  case_id: string;
  report_id: string;
  patient_name?: string | null;
  analysis_date?: string | null;
  is_synthetic: boolean;
  provenance_label: string;
  analysis_status?: string;
  report_valid?: boolean;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  mode?: OperatingMode;
  provider?: ProviderName;
  fallback_active?: boolean;
  blocks?: RichContentBlock[];
  citations?: CitationSource[];
  suggested_followups?: string[];
  disclaimer?: string | null;
  uncertainty_flags?: string[];
  isError?: boolean;
  isStreaming?: boolean;
  truncated?: boolean;
}

export type NavigationDestination =
  | "report_overview"
  | "tumor_measurements"
  | "anatomical_localization"
  | "classification_details"
  | "segmentation_metrics";

export interface NeuroNavigationEvent {
  destination: NavigationDestination;
  caseId?: string;
}
