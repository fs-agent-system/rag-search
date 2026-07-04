import { z } from 'zod';
import { formatValue, safeToolError, textResult, type ToolDependencies, type ToolExtra } from './types.js';

export const toolName = 'project_rag_context_pack';

export const inputSchema = {
  projectId: z.string().min(1),
  workspaceId: z.string().min(1).default('main-workspace'),
  role: z.string().min(1),
  task: z.string().min(1),
  queryLanguage: z.enum(['vi', 'en']).default('vi'),
  maxContextTokens: z.number().int().min(1).max(50000).default(8000),
  topK: z.number().int().min(1).max(100).default(10),
  requiredSourceTypes: z.array(z.string()).default([])
};

interface ContextPackResponse {
  context_pack_id: string;
  role: string;
  task_original: string;
  task_en: string;
  context: string;
  sources: Array<{ path?: string; source_type?: string | null; score?: number }>;
}

export async function handler(input: any, { client }: ToolDependencies, extra?: ToolExtra) {
  try {
    const response = await client.post<ContextPackResponse>('/v1/rag/context-pack', {
      project_id: input.projectId,
      workspace_id: input.workspaceId,
      role: input.role,
      task: input.task,
      query_language: input.queryLanguage,
      max_context_tokens: input.maxContextTokens,
      top_k: input.topK,
      required_source_types: input.requiredSourceTypes
    }, extra?.signal);

    const sources = response.sources.map((source, index) => `- [${index + 1}] ${formatValue(source.path)} | ${formatValue(source.source_type)} | score=${typeof source.score === 'number' ? source.score.toFixed(4) : 'n/a'}`).join('\n');
    return textResult(`<CONTEXT_PACK>\nContext Pack ID: ${formatValue(response.context_pack_id)}\nRole: ${formatValue(response.role)}\nTask Original: ${formatValue(response.task_original)}\nTask English: ${formatValue(response.task_en)}\n\nSources:\n${sources || 'No sources.'}\n\nContext:\n${formatValue(response.context)}\n</CONTEXT_PACK>`);
  } catch (error) {
    return safeToolError(error);
  }
}
