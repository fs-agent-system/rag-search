import { ragFetch } from "../../lib/rag-api";

export default async function Dashboard() {
  const ready = await ragFetch<{ status: string; roles: string[] }>("/v1/admin/ready");
  return <><h1>Dashboard</h1><p className="muted">Tổng quan trạng thái RAG, kết nối API, roles và tác vụ vận hành.</p><div className="grid"><section className="card"><h2>RAG API</h2><span className="badge">{ready.ok ? ready.data.status : "unavailable"}</span><p className="muted">{ready.ok ? "Admin CMS đang kết nối được rag-api." : ready.error}</p></section><section className="card"><h2>Roles</h2><p>{ready.ok ? ready.data.roles.join(", ") : "—"}</p></section><section className="card"><h2>Indexing</h2><p className="muted">Dùng trang Index Jobs để enqueue reindex với admin token.</p></section></div></>;
}
