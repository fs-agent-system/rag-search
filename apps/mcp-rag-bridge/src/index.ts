import { RagApiClient } from './clients/rag-api-client.js';

const client = new RagApiClient();
console.log('mcp-rag-bridge ready', Boolean(client));
