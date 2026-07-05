import type { LintResponse } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

export default async function WikiLint({ searchParams }: { searchParams: { page_id?: string } }) {
  const pageId = searchParams.page_id ?? "";
  const result = "page_id" in searchParams ? await hermesBrainFetch<LintResponse>("/wiki/lint", { method: "POST", body: JSON.stringify({ page_id: pageId || null }) }) : null;
  return <><h1>Wiki Lint</h1><form><label>Page ID (optional)<input name="page_id" defaultValue={pageId} /></label><button>Run lint</button></form>{result?.ok ? <section className="card"><h2>Status: <span className="badge">{result.data.status}</span></h2><p className="muted">Report: {result.data.report_path ?? "—"}</p><pre>{JSON.stringify(result.data, null, 2)}</pre></section> : result ? <p className="muted">{result.error}</p> : null}</>;
}
