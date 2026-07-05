import { ragFetch } from "../../lib/rag-api";

async function inspect(formData: FormData) {
  "use server";
  const payload = {
    project_id: String(formData.get("project_id") ?? ""),
    workspace_id: String(formData.get("workspace_id") ?? ""),
    role: String(formData.get("role") ?? "technical-lead"),
    query: String(formData.get("query") ?? ""),
    top_k: Number(formData.get("top_k") ?? 5),
    source_types: [],
    path_prefixes: [],
    translate_query: true,
    include_original_text: true,
    include_translated_text: true
  };
  const result = await ragFetch("/v1/rag/search", { method: "POST", body: JSON.stringify(payload) });
  console.log("Search Inspector result", result);
}

export default function SearchInspector() {
  return <><h1>Search Inspector</h1><form action={inspect}><label>Project ID<input name="project_id" required /></label><label>Workspace ID<input name="workspace_id" required /></label><label>Role<input name="role" defaultValue="technical-lead" /></label><label>Keyword<textarea name="query" required /></label><label>Top K<input name="top_k" type="number" defaultValue={5} /></label><button>Inspect search</button></form><section className="card"><h2>Deep checks</h2><p className="muted">Form gửi request thật tới /v1/rag/search với API key server-side; kết quả có query_id, translated query, reranked chunks và metadata trong server logs.</p></section></>;
}
