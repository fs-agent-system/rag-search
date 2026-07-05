import type { SourcesIngestResponse } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

async function ingest(formData: FormData) { "use server"; await hermesBrainFetch<SourcesIngestResponse>("/sources/ingest", { method: "POST", body: JSON.stringify(Object.fromEntries(formData.entries())) }); }
export default function SourceIngest() { return <><h1>Source Ingest</h1><form action={ingest}><label>Source path<input name="source_path" required /></label><label>Source type<input name="source_type" required defaultValue="document" /></label><label>Actor role<input name="actor_role" required defaultValue="admin" /></label><label>Compile mode<input name="compile_mode" defaultValue="update_related_pages" /></label><label>Content<textarea name="content" /></label><button>Ingest source</button></form></>; }
