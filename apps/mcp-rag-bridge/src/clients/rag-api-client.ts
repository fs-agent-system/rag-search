export interface RagApiClientOptions {
  baseUrl?: string;
  apiKey?: string;
  timeoutMs?: number;
}

export class RagApiSafeError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'RagApiSafeError';
  }
}

export class RagApiClient {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly timeoutMs: number;

  constructor(options: RagApiClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? process.env.HERMES_BRAIN_API_URL ?? process.env.RAG_API_URL ?? 'http://hermes-brain-api:9715').replace(/\/+$/, '');
    this.apiKey = options.apiKey ?? process.env.RAG_API_KEY ?? 'change-me';
    this.timeoutMs = options.timeoutMs ?? Number(process.env.RAG_API_TIMEOUT_MS ?? 15000);
  }

  async get<T>(path: string, signal?: AbortSignal): Promise<T> {
    return this.request<T>('GET', path, undefined, signal);
  }

  async post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
    return this.request<T>('POST', path, body, signal);
  }

  private async request<T>(method: 'GET' | 'POST', path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), this.timeoutMs);
    const abortListener = () => controller.abort();

    try {
      if (signal?.aborted) controller.abort();
      signal?.addEventListener('abort', abortListener, { once: true });

      const response = await fetch(`${this.baseUrl}${path}`, {
        method,
        headers: { 'content-type': 'application/json', authorization: `Bearer ${this.apiKey}` },
        ...(body === undefined ? {} : { body: JSON.stringify(body) }),
        signal: controller.signal
      });

      if (!response.ok) {
        throw new RagApiSafeError(`RAG API request failed with HTTP ${response.status}.`);
      }

      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof RagApiSafeError) throw error;
      if (error instanceof Error && error.name === 'AbortError') {
        throw new RagApiSafeError(`RAG API request timed out after ${this.timeoutMs}ms.`);
      }
      throw new RagApiSafeError('RAG API request failed. Check service availability and configuration.');
    } finally {
      clearTimeout(timeout);
      signal?.removeEventListener('abort', abortListener);
    }
  }
}
