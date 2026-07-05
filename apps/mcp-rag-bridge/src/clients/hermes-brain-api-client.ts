export interface HermesBrainApiClientOptions {
  baseUrl?: string;
  apiKey?: string;
  adminToken?: string;
  timeoutMs?: number;
}

export class HermesBrainApiSafeError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'HermesBrainApiSafeError';
  }
}

export class HermesBrainApiClient {
  private readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly adminToken?: string;
  private readonly timeoutMs: number;

  constructor(options: HermesBrainApiClientOptions = {}) {
    // Deprecated migration fallbacks: prefer HERMES_BRAIN_API_* over legacy RAG_API_* variables.
    this.baseUrl = (options.baseUrl ?? process.env.HERMES_BRAIN_API_URL ?? process.env.RAG_API_URL ?? 'http://hermes-brain-api:9715').replace(/\/+$/, '');
    this.apiKey = options.apiKey ?? process.env.HERMES_BRAIN_API_KEY ?? process.env.RAG_API_KEY ?? 'change-me';
    this.adminToken = options.adminToken ?? process.env.HERMES_BRAIN_ADMIN_TOKEN ?? process.env.RAG_API_ADMIN_TOKEN;
    this.timeoutMs = options.timeoutMs ?? Number(process.env.HERMES_BRAIN_API_TIMEOUT_MS ?? process.env.RAG_API_TIMEOUT_MS ?? 15000);
  }

  async get<T>(path: string, signal?: AbortSignal): Promise<T> {
    return this.request<T>('GET', path, undefined, signal);
  }

  async post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
    return this.request<T>('POST', path, body, signal);
  }

  private headers(path: string): Record<string, string> {
    const headers: Record<string, string> = { 'content-type': 'application/json', authorization: `Bearer ${this.apiKey}` };
    if (this.adminToken && this.isAdminPath(path)) headers['x-admin-token'] = this.adminToken;
    return headers;
  }

  private isAdminPath(path: string): boolean {
    return path.startsWith('/sources/ingest') || path.startsWith('/wiki/propose-patch') || path.startsWith('/wiki/lint') || path.startsWith('/wiki/commit') || path.startsWith('/wiki/audit');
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
        headers: this.headers(path),
        ...(body === undefined ? {} : { body: JSON.stringify(body) }),
        signal: controller.signal
      });

      if (!response.ok) {
        throw new HermesBrainApiSafeError(`Hermes Brain API request failed with HTTP ${response.status}.`);
      }

      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof HermesBrainApiSafeError) throw error;
      if (error instanceof Error && error.name === 'AbortError') {
        throw new HermesBrainApiSafeError(`Hermes Brain API request timed out after ${this.timeoutMs}ms.`);
      }
      throw new HermesBrainApiSafeError('Hermes Brain API request failed. Check service availability and configuration.');
    } finally {
      clearTimeout(timeout);
      signal?.removeEventListener('abort', abortListener);
    }
  }
}
