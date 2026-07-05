export default function JobDetail({ params }: { params: { jobId: string } }) {
  return <><h1>Job Detail</h1><section className="card"><h2>{params.jobId}</h2><p className="muted">Chi tiết trạng thái, counters, lỗi và timeline của job index/reindex. Trang này sẵn sàng gắn với Redis-backed job detail endpoint khi rag-api expose API đọc job.</p><pre>{JSON.stringify({ job_id: params.jobId, expected_fields: ["status", "project_id", "workspace_id", "files_indexed", "files_skipped_secret", "error"] }, null, 2)}</pre></section></>;
}
