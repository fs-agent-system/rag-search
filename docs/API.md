# API

Base URL: `http://localhost:9715`.

Protected endpoints require `Authorization: Bearer <RAG_API_KEY>`.

## GET /v1/health

Returns service status.

## POST /v1/index/workspace

Queues a workspace indexing job.

## POST /v1/rag/search

Searches project context with role-policy validation.

## POST /v1/rag/context-pack

Builds a task-oriented context pack.

## POST /v1/translate/vi-to-en

Normalizes Vietnamese technical text into English while preserving configured terms.
