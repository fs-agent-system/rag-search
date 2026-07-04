import { z } from 'zod';
import { formatValue, safeToolError, textResult, type ToolDependencies, type ToolExtra } from './types.js';

export const toolName = 'project_rag_search';

export const inputSchema = {
  projectId: z.string().min(1),
  workspaceId: z.string().min(1).default('main-workspace'),
  role: z.string().min(1),
  query: z.string().min(1),
  queryLanguage: z.enum(['vi', 'en']).default('vi'),
  topK: z.number().int().min(1).max(100).default(8),
  sourceTypes: z.array(z.string()).default([]),
  pathPrefixes: z.array(z.string()).default([])
};

interface SearchResponse {
  query_id: string;
  project_id: string;
  role: string;
  query_original: string;
  query_en: string;
  results: Array<{ path?: string; source_type?: string | null; score?: number; text?: string | null; original_text?: string | null; translated_text?: string | null }>;
}

export async function handler(input: any, { client }: ToolDependencies, extra?: ToolExtra) {
  try {
    const response = await client.post<SearchResponse>('/v1/rag/search', {
      project_id: input.projectId,
      workspace_id: input.workspaceId,
      role: input.role,
      query: input.query,
      query_language: input.queryLanguage,
      top_k: input.topK,
      source_types: input.sourceTypes,
      path_prefixes: input.pathPrefixes,
      translate_query: true,
      include_original_text: true,
      include_translated_text: true
    }, extra?.signal);

    const lines = [
      `Query Original: ${formatValue(response.query_original)}`,
      `Query English: ${formatValue(response.query_en)}`,
      `Role: ${formatValue(response.role)}`,
      ''
    ];

    response.results.forEach((result, index) => {
      lines.push(`[Result ${index + 1}]`);
      lines.push(`Path: ${formatValue(result.path)}`);
      lines.push(`Source Type: ${formatValue(result.source_type)}`);
      lines.push(`Score: ${typeof result.score === 'number' ? result.score.toFixed(4) : 'n/a'}`);
      lines.push('Content:');
      lines.push(formatValue(result.translated_text ?? result.text ?? result.original_text));
      lines.push('');
    });

    if (response.results.length === 0) lines.push('No results found.');
    return textResult(lines.join('\n').trim());
  } catch (error) {
    return safeToolError(error);
  }
}
