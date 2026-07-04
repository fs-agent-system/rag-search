import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { RagApiClient } from './clients/rag-api-client.js';
import * as ragSearch from './tools/rag-search.js';
import * as ragContextPack from './tools/rag-context-pack.js';
import * as ragIndex from './tools/rag-index.js';
import * as ragTranslate from './tools/rag-translate.js';

const client = new RagApiClient();
const dependencies = { client };

const server = new McpServer({ name: 'mcp-rag-bridge', version: '0.1.0' });

server.registerTool(ragSearch.toolName, {
  title: 'Project RAG Search',
  description: 'Search project RAG documents through the internal RAG API. Returns model-readable sources with original and English query text.',
  inputSchema: ragSearch.inputSchema
}, (input, extra) => ragSearch.handler(input, dependencies, extra));

server.registerTool(ragContextPack.toolName, {
  title: 'Project RAG Context Pack',
  description: 'Build a task-focused context pack before planning or implementing a large task.',
  inputSchema: ragContextPack.inputSchema
}, (input, extra) => ragContextPack.handler(input, dependencies, extra));

server.registerTool(ragIndex.toolName, {
  title: 'Project RAG Index',
  description: 'Queue workspace indexing through the internal RAG API.',
  inputSchema: ragIndex.inputSchema
}, (input, extra) => ragIndex.handler(input, dependencies, extra));

server.registerTool(ragTranslate.toolName, {
  title: 'Project RAG Translate',
  description: 'Translate Vietnamese project text to English through the internal RAG API.',
  inputSchema: ragTranslate.inputSchema
}, (input, extra) => ragTranslate.handler(input, dependencies, extra));

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

main().catch(() => {
  console.error('mcp-rag-bridge failed to start.');
  process.exit(1);
});
