import Link from "next/link";
import { ragFetch } from "../../lib/rag-api";

type IndexJob = {
  job_id: string;
  project_id?: string;
  workspace_id?: string;
  status?: string;
  files_scanned?: number;
  files_indexed?: number;
  chunks_indexed?: number;
  files_skipped_secret?: number;
  errors_count?: number;
  created_at?: string;
  updated_at?: string;
  queued_at?: string;
  started_at?: string;
  finished_at?: string;
  duration_ms?: number;
};

type SearchParams = { project_id?: string; workspace_id?: string; status?: string };

async function reindex(formData: FormData) {
  "use server";
  const payload = Object.fromEntries(formData.entries());
  await ragFetch("/v1/admin/reindex-workspace", { method: "POST", body: JSON.stringify(payload) });
}

function formatValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}

function buildQuery(searchParams: SearchParams) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(searchParams)) {
    if (value) query.set(key, value);
  }
  return query.toString();
}

export default async function IndexJobs({ searchParams }: { searchParams: SearchParams }) {
  const query = buildQuery(searchParams);
  const jobs = await ragFetch<{ jobs: IndexJob[] }>(`/v1/admin/index-jobs${query ? `?${query}` : ""}`);

  return (
    <>
      <h1>Index Jobs</h1>
      <p className="muted">List và filter Redis-backed indexing jobs theo project, workspace và status.</p>
      <div className="grid">
        <form action={reindex}>
          <h2>Enqueue reindex</h2>
          <label>Project ID<input name="project_id" required /></label>
          <label>Workspace ID<input name="workspace_id" required /></label>
          <label>Workspace path<input name="workspace_path" defaultValue="/workspace" /></label>
          <label>Source policy path<input name="source_policy_path" defaultValue="/config/source-policy.yml" /></label>
          <button>Start admin reindex</button>
        </form>
        <form>
          <h2>Filters</h2>
          <label>Project ID<input name="project_id" defaultValue={searchParams.project_id ?? ""} /></label>
          <label>Workspace ID<input name="workspace_id" defaultValue={searchParams.workspace_id ?? ""} /></label>
          <label>Status<input name="status" defaultValue={searchParams.status ?? ""} placeholder="queued, running, ok, partial, failed" /></label>
          <button>Apply filters</button>
        </form>
      </div>
      <section className="card">
        <h2>Job list</h2>
        {jobs.ok && jobs.data.jobs.length > 0 ? (
          <table>
            <thead><tr><th>Job</th><th>Project</th><th>Workspace</th><th>Status</th><th>Files</th><th>Chunks</th><th>Errors</th><th>Updated</th></tr></thead>
            <tbody>{jobs.data.jobs.map((job) => (
              <tr key={job.job_id}>
                <td><Link href={`/job/${job.job_id}`}>{job.job_id}</Link></td>
                <td>{formatValue(job.project_id)}</td>
                <td>{formatValue(job.workspace_id)}</td>
                <td><span className="badge">{formatValue(job.status)}</span></td>
                <td>{formatValue(job.files_indexed)} / {formatValue(job.files_scanned)}</td>
                <td>{formatValue(job.chunks_indexed)}</td>
                <td>{formatValue(job.errors_count)}</td>
                <td className="muted">{formatValue(job.updated_at ?? job.finished_at ?? job.created_at ?? job.queued_at)}</td>
              </tr>
            ))}</tbody>
          </table>
        ) : <p className="muted">{jobs.ok ? "Không tìm thấy job." : jobs.error}</p>}
      </section>
    </>
  );
}
