import type { RecallResponse } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

export default async function WikiRecall({ searchParams }: { searchParams: { query?: string; role?: string; project?: string; verify?: string } }) {
  const query = searchParams.query ?? "";
  const result = query ? await hermesBrainFetch<RecallResponse>("/wiki/recall", { method: "POST", body: JSON.stringify({ query, role: searchParams.role || null, project: searchParams.project || null, max_pages: 5, verify: searchParams.verify === "on" }) }) : null;
  return <><h1>Wiki Recall</h1><p className="muted">Recall context từ compiled wiki trước khi dùng fallback.</p><form><label>Query<textarea name="query" required defaultValue={query} /></label><div className="grid"><label>Role<input name="role" defaultValue={searchParams.role ?? ""} /></label><label>Project<input name="project" defaultValue={searchParams.project ?? ""} /></label><label>Verify<input name="verify" type="checkbox" defaultChecked={searchParams.verify === "on"} /></label></div><button>Recall</button></form>{result && !result.ok ? <section className="card"><h2>Error</h2><p className="muted">{result.error}</p></section> : null}{result?.ok ? <><section className="card"><h2>Answer context</h2><pre>{result.data.answer_context}</pre></section><section className="card"><h2>Pages</h2><pre>{JSON.stringify(result.data.pages, null, 2)}</pre></section><section className="card"><h2>Warnings</h2><pre>{JSON.stringify(result.data.warnings, null, 2)}</pre></section></> : null}</>;
}
