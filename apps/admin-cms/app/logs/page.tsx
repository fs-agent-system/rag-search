const sampleLogs = [
  { level: "info", source: "rag-api", message: "query_audit / indexing events appear here when log streaming endpoint is attached" },
  { level: "warning", source: "rag-worker", message: "Filter by service, level, project_id, job_id, query_id" }
];

export default function Logs() {
  return <><h1>Logs</h1><form><div className="grid"><label>Service<select><option>all</option><option>rag-api</option><option>rag-worker</option></select></label><label>Level<select><option>all</option><option>info</option><option>warning</option><option>error</option></select></label><label>Query<input placeholder="job_id, query_id, project_id" /></label></div><button type="button">Apply filter</button></form><table><thead><tr><th>Level</th><th>Source</th><th>Message</th></tr></thead><tbody>{sampleLogs.map((log) => <tr key={log.message}><td><span className="badge">{log.level}</span></td><td>{log.source}</td><td>{log.message}</td></tr>)}</tbody></table></>;
}
