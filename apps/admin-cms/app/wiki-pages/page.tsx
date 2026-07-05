import type { SearchResponse, WikiPage } from "../../lib/admin-types";
import { hermesBrainFetch } from "../../lib/hermes-brain-api";

export default async function WikiPages({ searchParams }: { searchParams: { query?: string; page_id?: string } }) {
  const query = searchParams.query ?? "";
  const pageId = searchParams.page_id ?? "";
  const search = query ? await hermesBrainFetch<SearchResponse>("/wiki/search", { method: "POST", body: JSON.stringify({ query, max_pages: 25 }) }) : null;
  const page = pageId ? await hermesBrainFetch<WikiPage>(`/wiki/page/${encodeURIComponent(pageId)}`) : null;
  return <><h1>Wiki Pages</h1><form><label>Search wiki<input name="query" defaultValue={query} /></label><label>Open page ID<input name="page_id" defaultValue={pageId} /></label><button>Load</button></form>{search?.ok ? <section className="card"><h2>Search results</h2><pre>{JSON.stringify(search.data, null, 2)}</pre></section> : search ? <p className="muted">{search.error}</p> : null}{page?.ok ? <section className="card"><h2>{page.data.title}</h2><p className="muted">{page.data.path} · {page.data.confidence}</p><pre>{page.data.body}</pre></section> : page ? <p className="muted">{page.error}</p> : null}</>;
}
