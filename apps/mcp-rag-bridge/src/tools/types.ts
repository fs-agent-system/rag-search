import type { HermesBrainApiClient } from '../clients/hermes-brain-api-client.js';

export interface ToolDependencies {
  client: HermesBrainApiClient;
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
  const message = error instanceof Error ? error.message : 'Hermes Brain tool failed.';
  return textResult(`Hermes Brain tool error: ${message}`, true);
}

export function formatValue(value: unknown): string {
  if (value === undefined || value === null || value === '') return 'n/a';
  return String(value);
}
