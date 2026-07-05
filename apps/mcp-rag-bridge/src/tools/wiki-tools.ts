import { z } from 'zod';
import { formatValue, safeToolError, textResult, type ToolDependencies, type ToolExtra } from './types.js';

type HttpMethod = 'GET' | 'POST';

interface WikiToolDefinition {
  toolName: string;
  title: string;
  description: string;
  inputSchema: Record<string, z.ZodTypeAny>;
  method: HttpMethod;
  path: string | ((input: any) => string);
  body?: (input: any) => unknown;
  formatter?: (response: any) => string;
}

const pageSummary = (page: any, index?: number) => [
  index === undefined ? undefined : `[Page ${index + 1}]`,
  `Page ID: ${formatValue(page.page_id)}`,
  `Path: ${formatValue(page.path)}`,
  `Title: ${formatValue(page.title)}`,
  `Confidence: ${formatValue(page.confidence)}`,
  `Last Verified: ${formatValue(page.last_verified)}`,
  page.summary ? `Summary: ${page.summary}` : undefined
].filter(Boolean).join('\n');

const pagesBlock = (pages: any[] = []) => pages.length > 0 ? pages.map(pageSummary).join('\n\n') : 'No pages found.';

function formatJson(response: unknown): string {
  return JSON.stringify(response, null, 2);
}

function createHandler(definition: WikiToolDefinition) {
  return async function handler(input: any, { client }: ToolDependencies, extra?: ToolExtra) {
    try {
      const path = typeof definition.path === 'function' ? definition.path(input) : definition.path;
      const response = definition.method === 'GET'
        ? await client.get(path, extra?.signal)
        : await client.post(path, definition.body?.(input) ?? input, extra?.signal);
      return textResult(definition.formatter?.(response) ?? formatJson(response));
    } catch (error) {
      return safeToolError(error);
    }
  };
}

export const toolDefinitions: WikiToolDefinition[] = [
  {
    toolName: 'wiki_recall',
    title: 'Wiki Recall',
    description: 'Recall compiled Hermes Brain wiki knowledge for a role and query.',
    inputSchema: {
      query: z.string().min(1),
      role: z.string().min(1).optional(),
      project: z.string().min(1).optional(),
      maxPages: z.number().int().min(1).max(25).default(5),
      verify: z.boolean().default(false)
    },
    method: 'POST',
    path: '/wiki/recall',
    body: (input) => ({ query: input.query, role: input.role, project: input.project, max_pages: input.maxPages, verify: input.verify }),
    formatter: (response) => [`Answer Context:\n${formatValue(response.answer_context)}`, '', 'Pages:', pagesBlock(response.pages), ...(response.warnings?.length ? ['', `Warnings:\n- ${response.warnings.join('\n- ')}`] : [])].join('\n')
  },
  {
    toolName: 'wiki_read_page',
    title: 'Wiki Read Page',
    description: 'Read one compiled Hermes Brain wiki page by page ID.',
    inputSchema: { pageId: z.string().min(1) },
    method: 'GET',
    path: (input) => `/wiki/page/${encodeURIComponent(input.pageId)}`,
    formatter: (page) => [`# ${formatValue(page.title)}`, `Page ID: ${formatValue(page.page_id)}`, `Path: ${formatValue(page.path)}`, `Status: ${formatValue(page.status)}`, `Confidence: ${formatValue(page.confidence)}`, `Last Verified: ${formatValue(page.last_verified)}`, '', formatValue(page.body)].join('\n')
  },
  {
    toolName: 'wiki_search',
    title: 'Wiki Search',
    description: 'Search compiled Hermes Brain wiki pages.',
    inputSchema: { query: z.string().min(1), maxPages: z.number().int().min(1).max(50).default(10) },
    method: 'POST',
    path: '/wiki/search',
    body: (input) => ({ query: input.query, max_pages: input.maxPages }),
    formatter: (response) => ['Pages:', pagesBlock(response.pages), ...(response.warnings?.length ? ['', `Warnings:\n- ${response.warnings.join('\n- ')}`] : [])].join('\n')
  },
  {
    toolName: 'wiki_ingest_source',
    title: 'Wiki Ingest Source',
    description: 'Ingest a source into Hermes Brain and compile or update related wiki pages.',
    inputSchema: { sourcePath: z.string().min(1), sourceType: z.string().min(1), actorRole: z.string().min(1), compileMode: z.string().default('update_related_pages'), content: z.string().optional() },
    method: 'POST',
    path: '/sources/ingest',
    body: (input) => ({ source_path: input.sourcePath, source_type: input.sourceType, actor_role: input.actorRole, compile_mode: input.compileMode, content: input.content })
  },
  {
    toolName: 'wiki_propose_patch',
    title: 'Wiki Propose Patch',
    description: 'Create a patch proposal for a compiled Hermes Brain wiki page.',
    inputSchema: { pageId: z.string().min(1), actorRole: z.string().min(1), reason: z.string().min(1), patch: z.string().min(1) },
    method: 'POST',
    path: '/wiki/propose-patch',
    body: (input) => ({ page_id: input.pageId, actor_role: input.actorRole, reason: input.reason, patch: input.patch })
  },
  {
    toolName: 'wiki_write_back',
    title: 'Wiki Write Back',
    description: 'Compatibility write-back tool that submits patch-style wiki updates for review.',
    inputSchema: { pageId: z.string().min(1), actorRole: z.string().min(1), reason: z.string().min(1), patch: z.string().min(1) },
    method: 'POST',
    path: '/wiki/propose-patch',
    body: (input) => ({ page_id: input.pageId, actor_role: input.actorRole, reason: input.reason, patch: input.patch })
  },
  {
    toolName: 'wiki_lint',
    title: 'Wiki Lint',
    description: 'Run Hermes Brain wiki lint checks globally or for one page.',
    inputSchema: { pageId: z.string().min(1).optional() },
    method: 'POST',
    path: '/wiki/lint',
    body: (input) => ({ page_id: input.pageId })
  },
  {
    toolName: 'wiki_verify_claim',
    title: 'Wiki Verify Claim',
    description: 'Verify a claim against compiled Hermes Brain wiki evidence.',
    inputSchema: { claim: z.string().min(1), maxPages: z.number().int().min(1).max(25).default(5) },
    method: 'POST',
    path: '/wiki/verify-claim',
    body: (input) => ({ claim: input.claim, max_pages: input.maxPages }),
    formatter: (response) => [`Verdict: ${formatValue(response.verdict)}`, '', 'Evidence Pages:', pagesBlock(response.pages), ...(response.warnings?.length ? ['', `Warnings:\n- ${response.warnings.join('\n- ')}`] : [])].join('\n')
  },
  {
    toolName: 'wiki_context_pack',
    title: 'Wiki Context Pack',
    description: 'Build a compact context pack from compiled Hermes Brain wiki recall.',
    inputSchema: { task: z.string().min(1), role: z.string().min(1).optional(), project: z.string().min(1).optional(), maxPages: z.number().int().min(1).max(25).default(8), verify: z.boolean().default(false) },
    method: 'POST',
    path: '/wiki/recall',
    body: (input) => ({ query: input.task, role: input.role, project: input.project, max_pages: input.maxPages, verify: input.verify }),
    formatter: (response) => [`<WIKI_CONTEXT_PACK>`, pagesBlock(response.pages), '', 'Context:', formatValue(response.answer_context), `</WIKI_CONTEXT_PACK>`].join('\n')
  }
];

export const tools = toolDefinitions.map((definition) => ({ ...definition, handler: createHandler(definition) }));

export const aliases = [
  { toolName: 'project_rag_search', targetToolName: 'wiki_search', title: 'Project RAG Search (deprecated migration alias)', description: 'Deprecated migration alias for wiki_search. Use wiki_search instead.' },
  { toolName: 'project_rag_recall', targetToolName: 'wiki_recall', title: 'Project RAG Recall (deprecated migration alias)', description: 'Deprecated migration alias for wiki_recall. Use wiki_recall instead.' },
  { toolName: 'project_rag_context_pack', targetToolName: 'wiki_context_pack', title: 'Project RAG Context Pack (deprecated migration alias)', description: 'Deprecated migration alias for wiki_context_pack. Use wiki_context_pack instead.' }
].map((alias) => {
  const target = tools.find((tool) => tool.toolName === alias.targetToolName);
  if (!target) throw new Error(`Missing alias target ${alias.targetToolName}`);
  return { ...target, ...alias, inputSchema: target.inputSchema, handler: target.handler };
});
