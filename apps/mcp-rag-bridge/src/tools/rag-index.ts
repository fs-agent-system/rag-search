import { z } from 'zod';
import { formatValue, safeToolError, textResult, type ToolDependencies, type ToolExtra } from './types.js';

export const toolName = 'project_rag_index';

export const inputSchema = {
  projectId: z.string().min(1),
  workspaceId: z.string().min(1).default('main-workspace'),
  workspacePath: z.string().min(1).default('/workspace'),
  forceRecreate: z.boolean().default(false),
  includePatterns: z.array(z.string()).default(['**/*.md', '**/*.ts', '**/*.py', '**/*.yml']),
  excludePatterns: z.array(z.string()).default(['**/node_modules/**', '**/.git/**', '**/.env']),
  translateViToEn: z.boolean().default(true)
};

interface IndexResponse { job_id: string; status: string; project_id: string; workspace_id: string }

export async function handler(input: any, { client }: ToolDependencies, extra?: ToolExtra) {
  try {
    const response = await client.post<IndexResponse>('/v1/index/workspace', {
      project_id: input.projectId,
      workspace_id: input.workspaceId,
      workspace_path: input.workspacePath,
      force_recreate: input.forceRecreate,
      include_patterns: input.includePatterns,
      exclude_patterns: input.excludePatterns,
      translate_vi_to_en: input.translateViToEn
    }, extra?.signal);

    return textResult(`Index Status: ${formatValue(response.status)}\nJob ID: ${formatValue(response.job_id)}\nProject ID: ${formatValue(response.project_id)}\nWorkspace ID: ${formatValue(response.workspace_id)}`);
  } catch (error) {
    return safeToolError(error);
  }
}
