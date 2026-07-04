import type { RagApiClient } from '../clients/rag-api-client.js';

export interface ToolDependencies {
  client: RagApiClient;
}

export interface ToolExtra {
  signal?: AbortSignal;
}

export interface TextToolResult {
  [key: string]: unknown;
  content: Array<{ type: 'text'; text: string }>;
  isError?: boolean;
}

export function textResult(text: string, isError = false): TextToolResult {
  return { content: [{ type: 'text', text }], ...(isError ? { isError: true } : {}) };
}

export function safeToolError(error: unknown): TextToolResult {
  const message = error instanceof Error ? error.message : 'RAG tool failed.';
  return textResult(`RAG tool error: ${message}`, true);
}

export function formatValue(value: unknown): string {
  if (value === undefined || value === null || value === '') return 'n/a';
  return String(value);
}
