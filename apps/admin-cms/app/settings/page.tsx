export default function Settings() {
  const settings = {
    HERMES_BRAIN_API_URL: process.env.HERMES_BRAIN_API_URL ?? process.env.RAG_API_URL ?? "http://hermes-brain-api:9715",
    HERMES_BRAIN_API_KEY: process.env.HERMES_BRAIN_API_KEY || process.env.RAG_API_KEY ? "configured server-side" : "missing",
    HERMES_BRAIN_ADMIN_TOKEN: process.env.HERMES_BRAIN_ADMIN_TOKEN || process.env.RAG_ADMIN_TOKEN ? "configured server-side" : "missing"
  };
  return <><h1>Settings / Integrations</h1><section className="card"><h2>Integration endpoints</h2><p className="muted">Các secrets không render ra client; trang chỉ hiển thị trạng thái cấu hình.</p><pre>{JSON.stringify(settings, null, 2)}</pre></section><section className="card"><h2>Security model</h2><p>Admin CMS được bảo vệ bằng HttpOnly cookie chứa Hermes Brain admin session token. Server-side requests tới Hermes Brain API tự gắn Authorization Bearer key và x-admin-token nếu được cấu hình.</p></section></>;
}
