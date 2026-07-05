export type ApiState<T> = { ok: true; data: T } | { ok: false; error: string };

const baseUrl = () => process.env.RAG_API_URL ?? "http://rag-api:9715";

export async function ragFetch<T>(path: string, init: RequestInit = {}): Promise<ApiState<T>> {
  const apiKey = process.env.RAG_API_KEY;
  const adminToken = process.env.RAG_ADMIN_TOKEN;
  if (!apiKey) return { ok: false, error: "RAG_API_KEY is not configured" };

  try {
    const res = await fetch(`${baseUrl()}${path}`, {
      ...init,
      cache: "no-store",
      headers: {
        "content-type": "application/json",
        authorization: `Bearer ${apiKey}`,
        ...(adminToken ? { "x-admin-token": adminToken } : {}),
        ...(init.headers ?? {})
      }
    });
    const text = await res.text();
    const data = text ? JSON.parse(text) : {};
    if (!res.ok) return { ok: false, error: data.detail ?? `RAG API returned ${res.status}` };
    return { ok: true, data };
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : "Unknown RAG API error" };
  }
}
