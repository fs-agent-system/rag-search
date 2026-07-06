export type HermesBrainConfidence = "low" | "medium" | "high" | "unknown";

export type WikiPageSummary = {
  page_id: string;
  path: string;
  title: string;
  summary: string;
  confidence: HermesBrainConfidence;
  last_verified: string | null;
};

export type WikiPage = WikiPageSummary & {
  status: string | null;
  frontmatter: Record<string, unknown>;
  body: string;
};

export type RecallRequest = {
  query: string;
  role?: string | null;
  project?: string | null;
  max_pages?: number;
  verify?: boolean;
};

export type RecallResponse = {
  answer_context: string;
  pages: WikiPageSummary[];
  warnings: string[];
};

export type SearchRequest = {
  query: string;
  max_pages?: number;
};

export type SearchResponse = {
  pages: WikiPageSummary[];
  warnings: string[];
};

export type ProposePatchRequest = {
  page_id: string;
  actor_role: string;
  reason: string;
  patch: string;
};

export type ProposePatchResponse = {
  proposal_id: number;
  status: "pending";
  page_id: string;
};

export type SourcesIngestRequest = {
  source_path: string;
  source_type: string;
  actor_role: string;
  compile_mode?: string;
  content?: string | null;
};

export type SourcesIngestResponse = {
  source_id: string;
  status: "ingested";
  created_pages: string[];
  updated_pages: string[];
  lint_warnings: string[];
};

export type LintRequest = {
  page_id?: string | null;
};

export type LintIssue = {
  rule_id: string;
  severity: "error" | "warning";
  path: string;
  message: string;
};

export type LintResponse = {
  status: "ok" | "warning" | "error";
  summary: Record<string, number>;
  issues: LintIssue[];
  report_path: string | null;
  warnings: string[];
};

export type VerifyClaimRequest = {
  claim: string;
  max_pages?: number;
};

export type VerifyClaimResponse = {
  verdict: "supported" | "needs_review" | "insufficient_evidence";
  pages: WikiPageSummary[];
  warnings: string[];
};
