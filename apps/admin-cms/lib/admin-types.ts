export type AdminIndexMode = "incremental" | "force_project" | "force_workspace" | "path_subset" | "recreate_collection";

export type AdminIndexJobSummary = Record<string, unknown> & {
  key?: string | null;
  job_id: string;
  project_id?: string | null;
  workspace_id?: string | null;
  status?: string | null;
  mode?: AdminIndexMode | string | null;
  files_scanned?: number;
  files_indexed?: number;
  chunks_indexed?: number;
  files_skipped_secret?: number;
  errors_count?: number;
  created_at?: string | null;
  updated_at?: string | null;
  queued_at?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  duration_ms?: number | null;
  ttl_seconds?: number | null;
};

export type AdminIndexJobDetail = AdminIndexJobSummary & {
  errors?: Array<Record<string, unknown> & { path?: string; error?: string }>;
};

export type AdminDashboardResponse = {
  collection: string;
  queue_length: number | null;
  locks: Array<{ key: string; project_id?: string | null; owner?: string | null; ttl_seconds?: number | null }>;
  recent_jobs: AdminIndexJobSummary[];
  health: Record<string, { status: string; error?: string | null } & Record<string, unknown>>;
  vector_count: number | null;
  metrics: Record<string, unknown>;
  recent_failed_jobs: AdminIndexJobSummary[];
};

export type AdminQueryInspectRequest = {
  project_id: string;
  workspace_id: string;
  role: string;
  query: string;
  query_language?: "vi" | "en";
  top_k?: number;
  source_types?: string[];
  path_prefixes?: string[];
  translate_query?: boolean;
  include_original_text?: boolean;
  include_translated_text?: boolean;
};

export type AdminQueryInspectResponse = {
  query_original: string;
  detected_language: string;
  query_en: string;
  translation?: Record<string, unknown> | null;
  cache: { key: string; hit: boolean; status: string; ttl_seconds?: number; cached_result_count?: number };
  role_policy: { role: string; applied: Record<string, unknown> };
  qdrant_filters: Record<string, unknown>;
  raw_candidates: Array<Record<string, unknown>>;
  reranked_results: Array<Record<string, unknown>>;
  score_explanations: Array<Record<string, unknown>>;
};

export type AdminLogEntry = Record<string, unknown> & {
  action?: string | null;
  level: string;
  source: string;
  message?: string | null;
  destructive: boolean;
  details: Record<string, unknown>;
  created_at?: string | null;
};

export type AdminIntegrationStatus = {
  api: { version: string } & Record<string, unknown>;
  qdrant: { url: string; collection: string; status: string; count: number | null } & Record<string, unknown>;
  redis: { url: string; status: string; queue_length: number | null } & Record<string, unknown>;
  active_config_paths: Record<string, string | null>;
  enabled_features: Record<string, boolean>;
};

export type AdminManualActionRequest = {
  reason?: string | null;
  confirm?: boolean;
};

export type AdminManualActionResponse = Record<string, unknown> & {
  status: string;
  project_id?: string | null;
  collection?: string | null;
  job_id?: string | null;
  retry_of?: string | null;
};
