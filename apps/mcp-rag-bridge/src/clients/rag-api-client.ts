export class RagApiClient {
  constructor(private baseUrl = process.env.RAG_API_URL ?? 'http://localhost:9715', private apiKey = process.env.RAG_API_KEY ?? 'change-me') {}

  async post<T>(path: string, body: unknown): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      method: 'POST',
      headers: {'content-type': 'application/json', 'x-api-key': this.apiKey},
      body: JSON.stringify(body)
    });
    if (!response.ok) throw new Error(`RAG API ${response.status}: ${await response.text()}`);
    return response.json() as Promise<T>;
  }
}
