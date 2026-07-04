import { z } from 'zod';
import { safeToolError, textResult, type ToolDependencies, type ToolExtra } from './types.js';

export const toolName = 'project_rag_translate';

export const inputSchema = {
  text: z.string().min(1),
  targetLanguage: z.literal('en').default('en'),
  mode: z.enum(['query', 'document', 'task']).default('query'),
  preserveTerms: z.boolean().default(true)
};

interface TranslateResponse { translated_text?: string; normalized_text_en?: string }

export async function handler(input: any, { client }: ToolDependencies, extra?: ToolExtra) {
  try {
    const response = await client.post<TranslateResponse>('/v1/translate/vi-to-en', {
      text: input.text,
      mode: input.mode,
      preserve_terms: input.preserveTerms
    }, extra?.signal);

    return textResult(response.translated_text ?? response.normalized_text_en ?? '');
  } catch (error) {
    return safeToolError(error);
  }
}
