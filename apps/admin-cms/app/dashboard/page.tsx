import type { AdminDashboardResponse } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

function statusBadge(status?: string | null) {
  return <span className="badge">{status ?? "unknown"}</span>;
}

function metricValue(dashboard: AdminDashboardResponse, key: string) {
  return dashboard.metrics?.[key];
}

function formatValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export default async function Dashboard() {
  const ready = await hermesBrainFetch<{ status: string; roles: string[] }>("/v1/admin/ready");
  const dashboard = await hermesBrainFetch<AdminDashboardResponse>("/v1/admin/dashboard");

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
          <h2>Requests</h2>
          <p className="metric">{dashboard.ok ? formatValue(metricValue(dashboard.data, "requests_total")) : "—"}</p>
          <p className="muted">Tổng HTTP requests từ rag-api.</p>
        </section>
        <section className="card">
          <h2>Searches</h2>
          <p className="metric">{dashboard.ok ? formatValue(metricValue(dashboard.data, "searches_total")) : "—"}</p>
          <p className="muted">RAG search calls theo API metrics.</p>
        </section>
        <section className="card">
          <h2>Errors</h2>
          <p className="metric">{dashboard.ok ? formatValue(metricValue(dashboard.data, "errors_total")) : "—"}</p>
          <p className="muted">Search errors và indexing errors: {dashboard.ok ? formatValue(metricValue(dashboard.data, "indexing_errors_total")) : "—"}</p>
        </section>
        <section className="card">
          <h2>Redis Index Queue</h2>
          <p className="metric">{dashboard.ok ? formatValue(dashboard.data.queue_length) : "—"}</p>
          <p className="muted">Key: rag:index:queue</p>
        </section>
        <section className="card">
          <h2>Chunks Indexed</h2>
          <p className="metric">{dashboard.ok ? formatValue(metricValue(dashboard.data, "chunks_indexed_total")) : "—"}</p>
          <p className="muted">Tổng chunks từ worker job summaries.</p>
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
      <section className="card">
        <h2>Recent Failed Jobs</h2>
        {dashboard.ok && dashboard.data.recent_failed_jobs.length > 0 ? (
          <table>
            <thead><tr><th>Job</th><th>Project</th><th>Status</th><th>Errors</th></tr></thead>
            <tbody>
              {dashboard.data.recent_failed_jobs.map((job) => (
                <tr key={job.key ?? job.job_id}>
                  <td>{job.job_id}</td>
                  <td>{formatValue(job.project_id)}</td>
                  <td>{statusBadge(job.status)}</td>
                  <td className="muted">{formatValue(job.errors_count)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="muted">Chưa có failed/partial job gần đây.</p>}
      </section>
    </>
  );
}
