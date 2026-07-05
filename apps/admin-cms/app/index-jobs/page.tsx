import Link from "next/link";
import { ragFetch } from "../../lib/rag-api";
import { ConfirmSubmit } from "./ConfirmSubmit";

type IndexJob = {
  job_id: string;
  project_id?: string;
  workspace_id?: string;
  status?: string;
  mode?: string;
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

async function enqueueIndexJob(formData: FormData) {
  "use server";
  const raw = Object.fromEntries(formData.entries());
  const payload = {
    ...raw,
    path_prefixes: String(raw.path_prefixes ?? "").split(",").map((value) => value.trim()).filter(Boolean)
  };
  await ragFetch("/v1/admin/index-jobs", { method: "POST", body: JSON.stringify(payload) });
}

async function deleteProjectChunks(formData: FormData) {
  "use server";
  const projectId = String(formData.get("project_id") ?? "");
  await ragFetch(`/v1/admin/projects/${encodeURIComponent(projectId)}/delete-chunks`, { method: "POST" });
}

async function recreateCollection() {
  "use server";
  await ragFetch("/v1/admin/collections/recreate", { method: "POST" });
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
        <form action={enqueueIndexJob}>
          <h2>Enqueue index job</h2>
          <label>Project ID<input name="project_id" required /></label>
          <label>Workspace ID<input name="workspace_id" required /></label>
          <label>Workspace path<input name="workspace_path" defaultValue="/workspace" /></label>
          <label>Source policy path<input name="source_policy_path" defaultValue="/config/source-policy.yml" /></label>
          <label>Mode<select name="mode" defaultValue="force_workspace"><option value="incremental">incremental</option><option value="force_project">force_project</option><option value="force_workspace">force_workspace</option><option value="path_subset">path_subset</option><option value="recreate_collection">recreate_collection</option></select></label>
          <label>Path prefixes (comma-separated)<input name="path_prefixes" placeholder="docs/,apps/rag-api/" /></label>
          <button>Start admin index job</button>
        </form>
        <form>
          <h2>Filters</h2>
          <label>Project ID<input name="project_id" defaultValue={searchParams.project_id ?? ""} /></label>
          <label>Workspace ID<input name="workspace_id" defaultValue={searchParams.workspace_id ?? ""} /></label>
          <label>Status<input name="status" defaultValue={searchParams.status ?? ""} placeholder="queued, running, ok, partial, failed" /></label>
          <button>Apply filters</button>
        </form>
      </div>
      <section className="card danger-zone">
        <h2>Danger zone</h2>
        <p className="muted">Các thao tác phá huỷ dữ liệu đều yêu cầu xác nhận và được ghi audit log ở rag:admin:audit.</p>
        <div className="grid">
          <ConfirmSubmit message="Xác nhận xoá toàn bộ chunks của project được nhập. Thao tác này phá huỷ dữ liệu index của project đó.">
            <div>
              <h3>Delete project chunks</h3>
              <p className="muted">Affected scope: project được nhập trong collection hiện tại.</p>
              <label>Project ID bị xoá chunks<input name="project_id" required /></label>
              <button formAction={deleteProjectChunks}>Delete chunks for project</button>
            </div>
          </ConfirmSubmit>
          <ConfirmSubmit message="Xác nhận xoá và tạo lại toàn bộ Qdrant collection. Mọi project/workspace trong collection hiện tại sẽ bị ảnh hưởng.">
            <div>
              <h3>Recreate collection</h3>
              <p className="muted">Affected scope: toàn bộ project/workspace/collection đang cấu hình trong rag-api.</p>
              <button formAction={recreateCollection}>Recreate entire collection</button>
            </div>
          </ConfirmSubmit>
        </div>
      </section>
      <section className="card">
        <h2>Job list</h2>
        {jobs.ok && jobs.data.jobs.length > 0 ? (
          <table>
            <thead><tr><th>Job</th><th>Project</th><th>Workspace</th><th>Mode</th><th>Status</th><th>Files</th><th>Chunks</th><th>Errors</th><th>Updated</th></tr></thead>
            <tbody>{jobs.data.jobs.map((job) => (
              <tr key={job.job_id}>
                <td><Link href={`/job/${job.job_id}`}>{job.job_id}</Link></td>
                <td>{formatValue(job.project_id)}</td>
                <td>{formatValue(job.workspace_id)}</td>
                <td>{formatValue(job.mode)}</td>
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
