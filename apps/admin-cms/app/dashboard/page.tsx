import { ragFetch } from "../../lib/rag-api";

type HealthStatus = { status: string; error?: string };
type DashboardData = {
  collection: string;
  queue_length: number | null;
  locks: Array<{ key: string; project_id?: string; owner?: string | null; ttl_seconds?: number }>;
  recent_jobs: Array<Record<string, unknown> & { key: string; job_id: string; status?: string; project_id?: string; ttl_seconds?: number }>;
  health: { redis?: HealthStatus; qdrant?: HealthStatus };
  vector_count: number | null;
};

function statusBadge(status?: string) {
  return <span className="badge">{status ?? "unknown"}</span>;
}

function formatValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export default async function Dashboard() {
  const ready = await ragFetch<{ status: string; roles: string[] }>("/v1/admin/ready");
  const dashboard = await ragFetch<DashboardData>("/v1/admin/dashboard");

  return (
    <>
      <h1>Dashboard</h1>
      <p className="muted">Tổng quan trạng thái RAG, Redis queue, locks, jobs gần đây và Qdrant collection.</p>
      <div className="grid">
        <section className="card">
          <h2>RAG API</h2>
          {statusBadge(ready.ok ? ready.data.status : "unavailable")}
          <p className="muted">{ready.ok ? "Admin CMS đang kết nối được rag-api." : ready.error}</p>
        </section>
        <section className="card">
          <h2>Health</h2>
          <p>Redis: {dashboard.ok ? statusBadge(dashboard.data.health.redis?.status) : statusBadge("unavailable")}</p>
          <p>Qdrant: {dashboard.ok ? statusBadge(dashboard.data.health.qdrant?.status) : statusBadge("unavailable")}</p>
          {!dashboard.ok ? <p className="muted">{dashboard.error}</p> : null}
        </section>
        <section className="card">
          <h2>Collection</h2>
          <p>{dashboard.ok ? dashboard.data.collection : "—"}</p>
          <p className="muted">Vector/chunk count: {dashboard.ok ? formatValue(dashboard.data.vector_count) : "—"}</p>
        </section>
        <section className="card">
          <h2>Roles</h2>
          <p>{ready.ok ? ready.data.roles.join(", ") : "—"}</p>
        </section>
        <section className="card">
          <h2>Redis Index Queue</h2>
          <p className="metric">{dashboard.ok ? formatValue(dashboard.data.queue_length) : "—"}</p>
          <p className="muted">Key: rag:index:queue</p>
        </section>
        <section className="card">
          <h2>Active Index Locks</h2>
          {dashboard.ok && dashboard.data.locks.length > 0 ? (
            <table>
              <tbody>
                {dashboard.data.locks.map((lock) => (
                  <tr key={lock.key}>
                    <td>{lock.project_id ?? lock.key}</td>
                    <td className="muted">owner: {formatValue(lock.owner)}</td>
                    <td className="muted">ttl: {formatValue(lock.ttl_seconds)}s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <p className="muted">Không có lock đang hoạt động.</p>}
        </section>
      </div>
      <section className="card">
        <h2>Recent Index Jobs</h2>
        {dashboard.ok && dashboard.data.recent_jobs.length > 0 ? (
          <table>
            <thead><tr><th>Job</th><th>Project</th><th>Status</th><th>TTL</th></tr></thead>
            <tbody>
              {dashboard.data.recent_jobs.map((job) => (
                <tr key={job.key}>
                  <td>{job.job_id}</td>
                  <td>{formatValue(job.project_id)}</td>
                  <td>{statusBadge(job.status)}</td>
                  <td className="muted">{formatValue(job.ttl_seconds)}s</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="muted">Chưa có job gần đây trong Redis.</p>}
      </section>
    </>
  );
}
