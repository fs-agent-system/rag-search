import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { HermesBrainApiClient } from './clients/hermes-brain-api-client.js';
import { aliases, tools } from './tools/wiki-tools.js';

const client = new HermesBrainApiClient();
const dependencies = { client };

const server = new McpServer({ name: 'mcp-hermes-brain-bridge', version: '0.2.0' });

for (const tool of [...tools, ...aliases]) {
  server.registerTool(tool.toolName, {
    title: tool.title,
    description: tool.description,
    inputSchema: tool.inputSchema
  }, (input, extra) => tool.handler(input, dependencies, extra));
}

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

main().catch(() => {
  console.error('mcp-hermes-brain-bridge failed to start.');
  process.exit(1);
});
