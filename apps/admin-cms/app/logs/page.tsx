import type { AdminLogEntry } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

function formatValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export default async function Logs() {
  const logs = await hermesBrainFetch<AdminLogEntry[]>("/v1/admin/logs");

  return (
    <>
      <h1>Logs</h1>
      <form>
        <div className="grid">
          <label>Service<select><option>all</option><option>rag-api</option><option>rag-worker</option></select></label>
          <label>Level<select><option>all</option><option>info</option><option>warning</option><option>error</option></select></label>
          <label>Query<input placeholder="job_id, query_id, project_id" /></label>
        </div>
        <button type="button">Apply filter</button>
      </form>
      {!logs.ok ? <section className="card"><h2>Unable to load logs</h2><p className="muted">{logs.error}</p></section> : null}
      <table>
        <thead><tr><th>Level</th><th>Source</th><th>Message</th><th>Created</th><th>Details</th></tr></thead>
        <tbody>
          {logs.ok && logs.data.length > 0 ? logs.data.map((log, index) => (
            <tr key={`${log.created_at ?? "log"}-${index}`}>
              <td><span className="badge">{log.level}</span></td>
              <td>{log.source}</td>
              <td>{formatValue(log.message ?? log.action)}</td>
              <td>{formatValue(log.created_at)}</td>
              <td><code>{formatValue(log.details)}</code></td>
            </tr>
          )) : <tr><td colSpan={5} className="muted">No admin audit logs found.</td></tr>}
        </tbody>
      </table>
    </>
  );
}
