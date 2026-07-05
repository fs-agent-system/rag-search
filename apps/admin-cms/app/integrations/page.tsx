import { ragFetch } from "../../lib/rag-api";

type IntegrationData = {
  api: { version: string };
  qdrant: { url: string; collection: string; status: string; count: number | null };
  redis: { url: string; status: string; queue_length: number | null };
  active_config_paths: { role_policy?: string | null; source_policy?: string | null; chunking_policy?: string | null };
  enabled_features: { translation: boolean; caching: boolean; metrics: boolean; rate_limit: boolean };
};

function statusBadge(status?: string) {
  return <span className="badge">{status ?? "unknown"}</span>;
}

function formatValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "enabled" : "disabled";
  return String(value);
}

export default async function Integrations() {
  const integrations = await ragFetch<IntegrationData>("/v1/admin/integrations");

  return (
    <>
      <h1>Integrations</h1>
      <p className="muted">Trạng thái kết nối RAG API, Qdrant, Redis, config policy và feature flags. URL nhạy cảm được mask bởi API.</p>
      {!integrations.ok ? <section className="card"><h2>Unable to load integrations</h2><p className="muted">{integrations.error}</p></section> : (
        <>
          <div className="grid">
            <section className="card"><h2>RAG API</h2><p>Version: {integrations.data.api.version}</p></section>
            <section className="card"><h2>Qdrant</h2><p>Status: {statusBadge(integrations.data.qdrant.status)}</p><p>URL: <code>{integrations.data.qdrant.url}</code></p><p>Collection: {integrations.data.qdrant.collection}</p><p>Count: {formatValue(integrations.data.qdrant.count)}</p></section>
            <section className="card"><h2>Redis</h2><p>Status: {statusBadge(integrations.data.redis.status)}</p><p>URL: <code>{integrations.data.redis.url}</code></p><p>Queue length: {formatValue(integrations.data.redis.queue_length)}</p></section>
          </div>
          <section className="card"><h2>Active config paths</h2><table><tbody>{Object.entries(integrations.data.active_config_paths).map(([name, path]) => <tr key={name}><td>{name}</td><td><code>{formatValue(path)}</code></td></tr>)}</tbody></table></section>
          <section className="card"><h2>Enabled features</h2><table><tbody>{Object.entries(integrations.data.enabled_features).map(([name, enabled]) => <tr key={name}><td>{name}</td><td>{formatValue(enabled)}</td></tr>)}</tbody></table></section>
        </>
      )}
    </>
  );
}
