import { ragFetch } from "../../lib/rag-api";

type InspectorResult = {
  query_original: string;
  detected_language: string;
  query_en: string;
  cache: { key: string; hit: boolean; status: string; ttl_seconds?: number; cached_result_count?: number };
  role_policy: { role: string; applied: Record<string, unknown> };
  qdrant_filters: Record<string, unknown>;
  raw_candidates: Array<Record<string, unknown>>;
  reranked_results: Array<Record<string, unknown>>;
  score_explanations: Array<Record<string, unknown>>;
};

type PageProps = {
  searchParams?: Promise<Record<string, string | string[] | undefined>> | Record<string, string | string[] | undefined>;
};

function valueOf(params: Record<string, string | string[] | undefined>, key: string, fallback = "") {
  const value = params[key];
  return Array.isArray(value) ? value[0] ?? fallback : value ?? fallback;
}

function listOf(value: string) {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function JsonBlock({ value }: { value: unknown }) {
  return <pre>{JSON.stringify(value, null, 2)}</pre>;
}

export default async function SearchInspector({ searchParams }: PageProps) {
  const params = searchParams ? await searchParams : {};
  const projectId = valueOf(params, "project_id");
  const workspaceId = valueOf(params, "workspace_id", "main-workspace");
  const role = valueOf(params, "role", "technical-lead");
  const query = valueOf(params, "query");
  const topK = valueOf(params, "top_k", "5");
  const sourceTypes = valueOf(params, "source_types");
  const pathPrefixes = valueOf(params, "path_prefixes");

  const shouldInspect = Boolean(projectId && workspaceId && role && query);
  const result = shouldInspect
    ? await ragFetch<InspectorResult>("/v1/admin/inspect-query", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          workspace_id: workspaceId,
          role,
          query,
          top_k: Number(topK),
          source_types: listOf(sourceTypes),
          path_prefixes: listOf(pathPrefixes),
          translate_query: true,
          include_original_text: true,
          include_translated_text: true,
        }),
      })
    : null;

  return (
    <>
      <h1>Search Inspector</h1>
      <p className="muted">Nhập từ khoá để xem từng bước pipeline: detect/translate, cache, role policy, Qdrant filter, raw candidates, rerank và score explanation.</p>
      <form>
        <div className="grid">
          <label>Project ID<input name="project_id" required defaultValue={projectId} /></label>
          <label>Workspace ID<input name="workspace_id" required defaultValue={workspaceId} /></label>
          <label>Role<input name="role" defaultValue={role} /></label>
          <label>Top K<input name="top_k" type="number" min={1} max={100} defaultValue={topK} /></label>
        </div>
        <label>Keyword<textarea name="query" required defaultValue={query} /></label>
        <div className="grid">
          <label>Source types <span className="muted">(comma-separated)</span><input name="source_types" defaultValue={sourceTypes} placeholder="docs, code" /></label>
          <label>Path prefixes <span className="muted">(comma-separated)</span><input name="path_prefixes" defaultValue={pathPrefixes} placeholder="apps/rag-api, docs" /></label>
        </div>
        <button>Inspect search</button>
      </form>

      {result && !result.ok ? <section className="card"><h2>Error</h2><p className="muted">{result.error}</p></section> : null}
      {result?.ok ? (
        <>
          <section className="card">
            <h2>Pipeline summary</h2>
            <div className="detail-grid">
              <p><strong>Original:</strong> {result.data.query_original}</p>
              <p><strong>Detected language:</strong> {result.data.detected_language}</p>
              <p><strong>Query EN:</strong> {result.data.query_en}</p>
              <p><strong>Cache:</strong> <span className="badge">{result.data.cache.status}</span></p>
            </div>
            <p className="muted">Cache key: {result.data.cache.key}</p>
          </section>
          <section className="card"><h2>Role policy applied</h2><JsonBlock value={result.data.role_policy} /></section>
          <section className="card"><h2>Qdrant filters</h2><JsonBlock value={result.data.qdrant_filters} /></section>
          <section className="card"><h2>Raw candidates before rerank ({result.data.raw_candidates.length})</h2><JsonBlock value={result.data.raw_candidates} /></section>
          <section className="card"><h2>Reranked results ({result.data.reranked_results.length})</h2><JsonBlock value={result.data.reranked_results} /></section>
          <section className="card"><h2>Score explanations by chunk</h2><JsonBlock value={result.data.score_explanations} /></section>
        </>
      ) : null}
    </>
  );
}
