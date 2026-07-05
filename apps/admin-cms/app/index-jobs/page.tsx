import Link from "next/link";
import { ragFetch } from "../../lib/rag-api";

async function reindex(formData: FormData) {
  "use server";
  const payload = {
    project_id: String(formData.get("project_id") ?? ""),
    workspace_id: String(formData.get("workspace_id") ?? ""),
    workspace_path: String(formData.get("workspace_path") ?? "/workspace"),
    source_policy_path: String(formData.get("source_policy_path") ?? "/config/source-policy.yml")
  };
  await ragFetch("/v1/admin/reindex-workspace", { method: "POST", body: JSON.stringify(payload) });
}

const recentJobs = [
  { id: "idx_latest", project: "configured-project", status: "queued/running/done from Redis", updated: "Kết nối endpoint jobs khi rag-api expose danh sách job" }
];

export default function IndexJobs() {
  return <><h1>Index Jobs</h1><div className="grid"><form action={reindex}><h2>Enqueue reindex</h2><label>Project ID<input name="project_id" required /></label><label>Workspace ID<input name="workspace_id" required /></label><label>Workspace path<input name="workspace_path" defaultValue="/workspace" /></label><label>Source policy path<input name="source_policy_path" defaultValue="/config/source-policy.yml" /></label><button>Start admin reindex</button></form><section className="card"><h2>Job list</h2><table><tbody>{recentJobs.map((job) => <tr key={job.id}><td><Link href={`/job/${job.id}`}>{job.id}</Link></td><td>{job.project}</td><td><span className="badge">{job.status}</span></td><td className="muted">{job.updated}</td></tr>)}</tbody></table></section></div></>;
}
