import Link from "next/link";
import { ragFetch } from "../../../lib/rag-api";

type JobError = { path?: string; error?: string } & Record<string, unknown>;
type IndexJob = Record<string, unknown> & { job_id: string; errors?: JobError[] };

function formatValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  return String(value);
}

export default async function JobDetail({ params }: { params: { jobId: string } }) {
  const job = await ragFetch<IndexJob>(`/v1/admin/index-jobs/${encodeURIComponent(params.jobId)}`);
  return (
    <>
      <p className="muted"><Link href="/index-jobs">← Back to Index Jobs</Link></p>
      <h1>Job Detail</h1>
      {job.ok ? (
        <>
          <section className="card">
            <h2>{job.data.job_id}</h2>
            <div className="detail-grid">
              {["project_id", "workspace_id", "status", "files_scanned", "files_indexed", "chunks_indexed", "files_skipped_secret", "errors_count", "queued_at", "started_at", "finished_at", "duration_ms", "created_at", "updated_at"].map((key) => (
                <p key={key}><strong>{key}</strong><br /><span className="muted">{formatValue(job.data[key])}</span></p>
              ))}
            </div>
          </section>
          <section className="card">
            <h2>File-level errors</h2>
            {Array.isArray(job.data.errors) && job.data.errors.length > 0 ? (
              <table>
                <thead><tr><th>Path</th><th>Error</th></tr></thead>
                <tbody>{job.data.errors.map((error, index) => (
                  <tr key={`${error.path ?? "job"}-${index}`}><td>{formatValue(error.path)}</td><td><pre>{formatValue(error.error ?? error)}</pre></td></tr>
                ))}</tbody>
              </table>
            ) : <p className="muted">Không có lỗi file-level.</p>}
          </section>
          <section className="card"><h2>Raw payload</h2><pre>{JSON.stringify(job.data, null, 2)}</pre></section>
        </>
      ) : <section className="card"><p className="muted">{job.error}</p></section>}
    </>
  );
}
