export type ApiState<T> = { ok: true; data: T } | { ok: false; error: string };

const baseUrl = () => process.env.HERMES_BRAIN_API_URL ?? process.env.RAG_API_URL ?? "http://hermes-brain-api:9715";

export async function hermesBrainFetch<T>(path: string, init: RequestInit = {}): Promise<ApiState<T>> {
  const apiKey = process.env.HERMES_BRAIN_API_KEY ?? process.env.RAG_API_KEY;
  const adminToken = process.env.HERMES_BRAIN_ADMIN_TOKEN ?? process.env.RAG_ADMIN_TOKEN;

  try {
    const res = await fetch(`${baseUrl()}${path}`, {
      ...init,
      cache: "no-store",
      headers: {
        "content-type": "application/json",
        ...(apiKey ? { authorization: `Bearer ${apiKey}` } : {}),
        ...(adminToken ? { "x-admin-token": adminToken } : {}),
        ...(init.headers ?? {})
      }
    });
    const text = await res.text();
    const data = text ? JSON.parse(text) : {};
    if (!res.ok) return { ok: false, error: data.detail ?? `Hermes Brain API returned ${res.status}` };
    return { ok: true, data };
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : "Unknown Hermes Brain API error" };
  }
}
