export default function Settings() {
  const settings = {
    RAG_API_URL: process.env.RAG_API_URL ?? "http://rag-api:9715",
    RAG_API_KEY: process.env.RAG_API_KEY ? "configured server-side" : "missing",
    RAG_ADMIN_TOKEN: process.env.RAG_ADMIN_TOKEN ? "configured server-side" : "missing"
  };
  return <><h1>Settings / Integrations</h1><section className="card"><h2>Integration endpoints</h2><p className="muted">Các secrets không render ra client; trang chỉ hiển thị trạng thái cấu hình.</p><pre>{JSON.stringify(settings, null, 2)}</pre></section><section className="card"><h2>Security model</h2><p>Admin CMS được bảo vệ bằng HttpOnly cookie chứa admin session token. Server-side requests tới rag-api tự gắn Authorization Bearer RAG_API_KEY và x-admin-token RAG_ADMIN_TOKEN.</p></section></>;
}
