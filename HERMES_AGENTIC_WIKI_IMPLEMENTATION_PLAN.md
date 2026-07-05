# Hermes Brain — Agentic Wiki Memory Layer Implementation Plan

> Target readers: Claude Code, Codex, Hermes technical-lead, developer-backend, devops, qa-tester, project-coordinator.
>
> Goal: Build an Agentic Wiki system to replace RAG-first memory in Hermes Agent with a durable, structured, continuously refined knowledge base.

---

## 0. Executive Summary

Hermes currently plans to use a RAG-style memory system with Qdrant, Redis, context packs, translation, and project-specific retrieval. This document proposes replacing the **RAG-first approach** with an **Agentic Wiki-first memory architecture**.

The core shift:

```txt
Old model:
User query → embed query → retrieve raw chunks → re-synthesize answer every time

New model:
User query → read compiled wiki pages → verify only when needed → answer → write reusable insight back
```

The Agentic Wiki acts as the durable memory layer of Hermes. Raw sources are ingested once, compiled into structured wiki pages, cross-linked, verified, linted, and refined over time. Vector search remains optional and secondary.

Recommended system name:

```txt
Hermes Brain — Agentic Wiki Memory Layer
```

Recommended service name:

```txt
hermes-brain-api
```

Recommended API port:

```txt
9715
```

---

## 1. Objectives

### 1.1 Primary Objectives

1. Replace stateless RAG retrieval with a durable compiled knowledge base.
2. Let Hermes agents recall reusable project knowledge consistently across sessions.
3. Store knowledge as structured Markdown pages with source references and audit history.
4. Allow agents to ingest, compile, update, lint, and verify knowledge.
5. Keep Qdrant as an optional semantic index over compiled wiki pages, not raw chunks.
6. Integrate with Hermes Agent through MCP tools.
7. Preserve compatibility with existing `project_rag_*` tool names through aliases during migration.

### 1.2 Non-goals for MVP

The MVP should **not** attempt to build a complex enterprise knowledge graph first.

Avoid during MVP:

```txt
- Full graph database
- Multi-tenant RBAC UI
- Realtime collaborative editor
- Complex vector-only retrieval
- Fully autonomous unsupervised wiki rewrite
- Secret scanning beyond denylist + basic pattern checks
- UI dashboard beyond basic API/status output
```

---

## 2. Design Principles

### 2.1 Wiki is Source of Truth

The compiled wiki is the primary source of operational knowledge.

Raw sources remain available for verification, but normal query flow should read the compiled wiki first.

### 2.2 Raw Sources Are Immutable

Raw sources should be treated as append-only or read-only records.

Agents compile from raw sources into wiki pages. They should not mutate raw source files.

### 2.3 Every Claim Needs Traceability

Every important wiki page must include `source_refs`.

A page without source references is considered low confidence or draft.

### 2.4 Qdrant Is Secondary

Qdrant should index wiki page summaries or section summaries. It should not become the long-term source of truth.

### 2.5 Redis Is Runtime State Only

Redis is used for queues, locks, temporary cache, and recent context. It is not long-term memory.

### 2.6 Git Owns Versioning

The wiki repository should be versioned by Git. Every meaningful change should be traceable through commits and audit records.

### 2.7 Agents Propose, Reviewers Approve

Most agents should propose patches. Only approved roles should directly write sensitive or architectural pages.

---

## 3. High-level Architecture

```txt
Hermes Agents
  ├── manager
  ├── project-coordinator
  ├── technical-lead
  ├── developer-backend
  ├── developer-frontend
  ├── devops
  ├── qa-tester
  ├── designer
  └── account-manager

        ↓ MCP

Hermes Brain MCP Bridge
  ├── wiki_recall
  ├── wiki_read_page
  ├── wiki_search
  ├── wiki_ingest_source
  ├── wiki_propose_patch
  ├── wiki_write_back
  ├── wiki_lint
  ├── wiki_verify_claim
  └── wiki_context_pack

        ↓ HTTP :9715

Hermes Brain API
  ├── Markdown Wiki Repository Adapter
  ├── Source Registry
  ├── Markdown + YAML Frontmatter Parser
  ├── Wiki Recall Service
  ├── Ingestion Service
  ├── Patch Service
  ├── Lint Service
  ├── Verification Service
  ├── PostgreSQL Metadata/Audit
  ├── Redis Queue/Lock/Cache
  └── Qdrant Optional Semantic Index

        ↓

hermes-brain Git Repository
  ├── raw/
  ├── wiki/
  ├── templates/
  ├── lint/
  ├── AGENTS.md
  ├── SCHEMA.md
  ├── index.md
  └── log.md
```

---

## 4. Repository Structure

Create a dedicated repository or folder:

```txt
hermes-brain/
  AGENTS.md
  SCHEMA.md
  index.md
  log.md

  raw/
    github/
      issues/
      prs/
      commits/
    docs/
    meetings/
    logs/
    external/
    assets/

  wiki/
    overview/
    architecture/
    decisions/
    roles/
    modules/
    workflows/
    runbooks/
    errors/
    lessons/
    skills/
    glossary/
    queries/

  templates/
    decision.md
    role.md
    module.md
    runbook.md
    error.md
    skill.md
    query.md
    workflow.md
    lesson.md

  lint/
    rules.yaml
    reports/

  scripts/
    wiki_lint.py
    wiki_index.py
    wiki_verify.py
    wiki_reindex.py
```

---

## 5. Important Top-level Files

### 5.1 `AGENTS.md`

Defines how agents interact with Hermes Brain.

Minimum content:

```md
# Hermes Brain Agent Rules

## Core Rule
Always check compiled wiki knowledge before raw source retrieval.

## Query Rule
1. Read `index.md`.
2. Locate relevant compiled wiki pages.
3. Read page frontmatter and body.
4. Check `confidence`, `status`, and `last_verified`.
5. Verify raw sources only when confidence is low, page is stale, or the user asks for evidence.
6. Answer using compiled wiki knowledge.
7. If the answer creates reusable knowledge, propose a wiki write-back.

## Ingest Rule
1. Register source.
2. Hash source.
3. Classify source type.
4. Create or update compiled pages.
5. Update related pages.
6. Update `index.md`.
7. Append `log.md`.
8. Run lint.

## Write Rule
No silent overwrite. Use patch-style changes. Preserve previous rationale.

## Secret Rule
Never ingest secrets, API keys, tokens, private keys, `.env`, credential files, or personal sensitive data.
```

### 5.2 `SCHEMA.md`

Defines page types, required frontmatter fields, section conventions, link conventions, and lint rules.

### 5.3 `index.md`

Human-readable and agent-readable wiki navigation map.

Example:

```md
# Hermes Brain Index

## Start Here
- [[overview/hermes-agent-workflow]]
- [[architecture/memory-layer]]
- [[decisions/ADR-0001-use-agentic-wiki]]

## Roles
- [[roles/project-coordinator]]
- [[roles/technical-lead]]
- [[roles/developer-backend]]
- [[roles/developer-frontend]]
- [[roles/devops]]
- [[roles/qa-tester]]
- [[roles/designer]]
- [[roles/account-manager]]

## Runbooks
- [[runbooks/setup-hermes-agent]]
- [[runbooks/reset-hermes-agent-macos]]
- [[runbooks/github-issue-handoff]]
```

### 5.4 `log.md`

Append-only operation log.

Example:

```md
# Hermes Brain Log

## 2026-07-05

### Ingested
- Ingested `raw/docs/hermes-rag-plan.md`.
- Created `wiki/decisions/ADR-0001-use-agentic-wiki.md`.
- Updated `wiki/architecture/memory-layer.md`.

### Lint
- No missing source references.
- 2 stale pages detected.
```

---

## 6. Wiki Page Types

### 6.1 Supported Types

```yaml
type:
  - overview
  - architecture
  - decision
  - role
  - module
  - workflow
  - runbook
  - error
  - lesson
  - skill
  - glossary
  - query
  - external-research
```

### 6.2 Standard Frontmatter

Every wiki page should include:

```yaml
---
id: unique-page-id
type: decision
status: draft | active | accepted | deprecated | stale
owner: technical-lead
project: hermes-agent-workflow
related_roles:
  - technical-lead
  - project-coordinator
source_refs:
  - raw/docs/example.md
confidence: high | medium | low
last_verified: 2026-07-05
tags:
  - memory
  - agentic-wiki
---
```

Required fields:

```txt
id
type
status
owner
source_refs
confidence
last_verified
```

---

## 7. Templates

### 7.1 Decision / ADR Template

Path:

```txt
templates/decision.md
```

Content:

```md
---
id: adr-XXXX-short-title
type: decision
status: draft
owner: technical-lead
project: hermes-agent-workflow
related_roles:
  - technical-lead
source_refs: []
confidence: medium
last_verified: YYYY-MM-DD
tags: []
---

# ADR-XXXX: Title

## Status

Draft | Accepted | Deprecated

## Context

Describe the situation and constraints.

## Decision

State the decision clearly.

## Rationale

Explain why this decision was made.

## Consequences

Describe trade-offs, risks, and required follow-up work.

## Related Pages

- [[architecture/example]]

## Verification

Describe how this decision can be checked later.
```

### 7.2 Role Template

```md
---
id: role-example
type: role
status: active
owner: project-coordinator
project: hermes-agent-workflow
related_roles: []
source_refs: []
confidence: medium
last_verified: YYYY-MM-DD
tags:
  - role
---

# Role: Example

## Mission

## Responsibilities

## Allowed Actions

## Forbidden Actions

## Required Inputs

## Required Outputs

## Handoff Rules

## Related Workflows
```

### 7.3 Module Template

```md
---
id: module-example
type: module
status: active
owner: technical-lead
project: hermes-agent-workflow
related_roles:
  - developer-backend
source_refs: []
confidence: medium
last_verified: YYYY-MM-DD
tags:
  - module
---

# Module: Example

## Purpose

## Responsibilities

## Non-responsibilities

## Interfaces

## Data Model

## Dependencies

## Failure Modes

## Related Pages
```

### 7.4 Runbook Template

```md
---
id: runbook-example
type: runbook
status: active
owner: devops
project: hermes-agent-workflow
related_roles:
  - devops
source_refs: []
confidence: medium
last_verified: YYYY-MM-DD
tags:
  - runbook
---

# Runbook: Example

## When to Use

## Prerequisites

## Steps

## Verification

## Rollback

## Common Errors

## Related Pages
```

### 7.5 Error Template

```md
---
id: error-example
type: error
status: active
owner: devops
project: hermes-agent-workflow
related_roles:
  - devops
source_refs: []
confidence: medium
last_verified: YYYY-MM-DD
tags:
  - error
---

# Error: Example

## Symptoms

## Root Cause

## Fix

## Verification

## Prevention

## Related Runbooks
```

### 7.6 Skill Template

```md
---
id: skill-example
type: skill
status: active
owner: project-coordinator
project: hermes-agent-workflow
related_roles: []
source_refs: []
confidence: medium
last_verified: YYYY-MM-DD
tags:
  - skill
trigger: []
---

# Skill: Example

## When to Use

## Inputs

## Steps

## Output

## Constraints

## Evidence

## Related Pages
```

---

## 8. Initial Wiki Pages to Create

### 8.1 Decisions

```txt
wiki/decisions/ADR-0001-use-agentic-wiki.md
wiki/decisions/ADR-0002-qdrant-as-secondary-index.md
wiki/decisions/ADR-0003-git-native-wiki-store.md
wiki/decisions/ADR-0004-mcp-as-agent-interface.md
```

### 8.2 Architecture

```txt
wiki/architecture/memory-layer.md
wiki/architecture/hermes-brain-api.md
wiki/architecture/wiki-mcp-bridge.md
wiki/architecture/ingestion-pipeline.md
wiki/architecture/lint-and-verification.md
```

### 8.3 Roles

```txt
wiki/roles/manager.md
wiki/roles/project-coordinator.md
wiki/roles/technical-lead.md
wiki/roles/developer-backend.md
wiki/roles/developer-frontend.md
wiki/roles/devops.md
wiki/roles/qa-tester.md
wiki/roles/designer.md
wiki/roles/account-manager.md
```

### 8.4 Modules

```txt
wiki/modules/hermes-runtime.md
wiki/modules/hermes-brain-api.md
wiki/modules/wiki-mcp-bridge.md
wiki/modules/github-project-board.md
wiki/modules/9router.md
wiki/modules/qdrant-secondary-index.md
wiki/modules/redis-runtime-state.md
wiki/modules/postgres-metadata-store.md
```

### 8.5 Runbooks

```txt
wiki/runbooks/setup-hermes-brain.md
wiki/runbooks/query-hermes-brain.md
wiki/runbooks/ingest-new-source.md
wiki/runbooks/write-back-reusable-insight.md
wiki/runbooks/run-wiki-lint.md
wiki/runbooks/rebuild-wiki-index.md
wiki/runbooks/no-secret-ingestion-check.md
```

### 8.6 Errors

```txt
wiki/errors/9router-request-is-not-defined.md
wiki/errors/cloudflared-origin-cert-missing.md
wiki/errors/docker-volume-mount-not-directory.md
```

### 8.7 Skills

```txt
wiki/skills/compile-source-to-wiki.md
wiki/skills/create-github-issue.md
wiki/skills/agent-handoff.md
wiki/skills/triage-error-log.md
wiki/skills/write-daily-digest.md
```

---

## 9. Data Model

### 9.1 PostgreSQL Schema

PostgreSQL stores metadata and audit information. Markdown files remain the source of truth.

```sql
CREATE TABLE wiki_sources (
  id TEXT PRIMARY KEY,
  source_type TEXT NOT NULL,
  source_path TEXT NOT NULL,
  source_hash TEXT NOT NULL,
  title TEXT,
  authority TEXT DEFAULT 'normal',
  created_at TIMESTAMPTZ DEFAULT now(),
  ingested_at TIMESTAMPTZ,
  status TEXT DEFAULT 'pending'
);

CREATE TABLE wiki_pages (
  id TEXT PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  type TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT DEFAULT 'active',
  owner_role TEXT,
  confidence TEXT DEFAULT 'medium',
  last_verified TIMESTAMPTZ,
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE wiki_page_sources (
  page_id TEXT REFERENCES wiki_pages(id),
  source_id TEXT REFERENCES wiki_sources(id),
  PRIMARY KEY (page_id, source_id)
);

CREATE TABLE wiki_audit_events (
  id BIGSERIAL PRIMARY KEY,
  actor_role TEXT NOT NULL,
  action TEXT NOT NULL,
  page_id TEXT,
  source_id TEXT,
  summary TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE wiki_lint_findings (
  id BIGSERIAL PRIMARY KEY,
  page_id TEXT,
  severity TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  message TEXT NOT NULL,
  status TEXT DEFAULT 'open',
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE wiki_patch_proposals (
  id BIGSERIAL PRIMARY KEY,
  page_id TEXT,
  actor_role TEXT NOT NULL,
  patch TEXT NOT NULL,
  reason TEXT,
  status TEXT DEFAULT 'pending',
  created_at TIMESTAMPTZ DEFAULT now(),
  reviewed_at TIMESTAMPTZ,
  reviewed_by TEXT
);
```

### 9.2 Redis Keys

```txt
wiki:lock:<page_id>
wiki:job:<job_id>
wiki:ingest:queue
wiki:lint:queue
wiki:recent-context:<role>
wiki:cache:recall:<hash>
wiki:cache:page:<page_id>
```

### 9.3 Qdrant Payload

Index compiled page summaries, not raw chunks.

```json
{
  "page_id": "runbook-reset-hermes-agent-macos",
  "path": "wiki/runbooks/reset-hermes-agent-macos.md",
  "type": "runbook",
  "title": "Reset Hermes Agent on macOS",
  "summary": "Steps to clean and reinstall Hermes Agent on macOS.",
  "owner_role": "devops",
  "project": "hermes-agent-workflow",
  "tags": ["hermes", "macos", "reset"],
  "last_verified": "2026-07-05",
  "source_refs": ["raw/docs/reset-hermes-agent-macos.md"]
}
```

---

## 10. Hermes Brain API

### 10.1 Service Requirements

Service name:

```txt
hermes-brain-api
```

Default port:

```txt
9715
```

Recommended stack:

```txt
Option A: FastAPI + Python
Option B: NestJS + TypeScript
```

Given the previous RAG plan was Python/FastAPI-oriented, MVP can start with FastAPI for speed.

### 10.2 Environment Variables

```env
HERMES_BRAIN_API_HOST=0.0.0.0
HERMES_BRAIN_API_PORT=9715
HERMES_BRAIN_PATH=/data/hermes-brain
DATABASE_URL=postgresql://hermes:hermes@postgres:5432/hermes_brain
REDIS_URL=redis://redis:6379
QDRANT_URL=http://qdrant:6333
QDRANT_ENABLED=false
HERMES_BRAIN_GIT_ENABLED=true
HERMES_BRAIN_SECRET_SCAN_ENABLED=true
```

### 10.3 Endpoints

#### Health

```txt
GET /health
GET /status
```

#### Wiki

```txt
GET  /wiki/pages
GET  /wiki/pages/{page_id}
POST /wiki/search
POST /wiki/recall
POST /wiki/context-pack
POST /wiki/propose-patch
POST /wiki/write-back
```

#### Sources

```txt
POST /sources/register
POST /sources/ingest
GET  /sources/{source_id}
GET  /sources
```

#### Lint

```txt
POST /lint/run
GET  /lint/findings
POST /lint/findings/{id}/resolve
```

#### Verification

```txt
POST /verify/claim
POST /verify/page
```

#### Admin

```txt
POST /admin/reindex
POST /admin/rebuild-index-md
POST /admin/commit
GET  /admin/audit-log
```

---

## 11. API Contracts

### 11.1 `POST /wiki/recall`

Request:

```json
{
  "query": "How should Hermes replace RAG with Agentic Wiki?",
  "role": "technical-lead",
  "project": "hermes-agent-workflow",
  "max_pages": 5,
  "verify": false
}
```

Response:

```json
{
  "answer_context": "Compiled context for the agent to use.",
  "pages": [
    {
      "page_id": "adr-0001-use-agentic-wiki",
      "path": "wiki/decisions/ADR-0001-use-agentic-wiki.md",
      "title": "ADR-0001: Use Agentic Wiki as Hermes Memory Layer",
      "summary": "Hermes will use Agentic Wiki as the primary memory layer.",
      "confidence": "high",
      "last_verified": "2026-07-05"
    }
  ],
  "warnings": []
}
```

### 11.2 `POST /wiki/propose-patch`

Request:

```json
{
  "page_id": "architecture-memory-layer",
  "actor_role": "developer-backend",
  "reason": "Add implementation detail for Redis lock usage.",
  "patch": "@@ markdown patch content @@"
}
```

Response:

```json
{
  "proposal_id": 12,
  "status": "pending",
  "page_id": "architecture-memory-layer"
}
```

### 11.3 `POST /sources/ingest`

Request:

```json
{
  "source_path": "raw/docs/hermes-rag-plan.md",
  "source_type": "markdown_doc",
  "actor_role": "project-coordinator",
  "compile_mode": "update_related_pages"
}
```

Response:

```json
{
  "source_id": "raw-docs-hermes-rag-plan-md",
  "status": "ingested",
  "created_pages": [
    "wiki/decisions/ADR-0001-use-agentic-wiki.md"
  ],
  "updated_pages": [
    "wiki/architecture/memory-layer.md"
  ],
  "lint_warnings": []
}
```

---

## 12. MCP Tools

### 12.1 Required Tools

```txt
wiki_recall
wiki_read_page
wiki_search
wiki_ingest_source
wiki_propose_patch
wiki_write_back
wiki_lint
wiki_verify_claim
wiki_context_pack
```

### 12.2 Backward Compatible Aliases

```txt
project_rag_search        -> wiki_recall
project_rag_context_pack  -> wiki_context_pack
project_rag_index         -> wiki_ingest_source
project_rag_translate     -> optional translation helper before wiki_recall
```

### 12.3 Tool Definition: `wiki_recall`

```json
{
  "name": "wiki_recall",
  "description": "Recall compiled Hermes Brain knowledge for a role and query.",
  "input_schema": {
    "type": "object",
    "properties": {
      "query": { "type": "string" },
      "role": { "type": "string" },
      "project": { "type": "string" },
      "max_pages": { "type": "integer", "default": 5 },
      "verify": { "type": "boolean", "default": false }
    },
    "required": ["query", "role"]
  }
}
```

---

## 13. Query Workflow

```txt
User asks question
  → Hermes identifies role/context
  → call wiki_recall
  → read relevant compiled pages
  → verify raw source only if stale/low-confidence
  → answer user
  → if answer is reusable, call wiki_write_back or wiki_propose_patch
```

Example:

```txt
User: "Lỗi Request is not defined trong 9Router xử lý sao?"

Hermes flow:
1. wiki_recall("9Router Request is not defined", role="devops")
2. Read wiki/errors/9router-request-is-not-defined.md
3. Read wiki/runbooks/check-node-runtime.md
4. Answer with fix and prevention
5. Write back any new reusable insight
```

---

## 14. Ingest Workflow

```txt
New source arrives
  → register source
  → hash source
  → check denylist and secret patterns
  → classify source type
  → compile source summary
  → update related pages
  → update index.md
  → append log.md
  → run lint
  → commit changes
```

A single source can update multiple wiki pages.

Example:

```txt
raw/github/issues/123.md
  → wiki/workflows/github-issue-handoff.md
  → wiki/roles/project-coordinator.md
  → wiki/modules/github-project-board.md
  → wiki/lessons/agent-handoff-bottleneck.md
  → index.md
  → log.md
```

---

## 15. Write-back Workflow

When a user interaction produces reusable operational knowledge:

```txt
answer
  → detect reusable insight
  → create/update page proposal
  → include conversation/export/source ref when available
  → append log
  → run lint
```

Examples:

```txt
- New Docker error explanation → wiki/errors/docker-volume-mount-not-directory.md
- New setup sequence → wiki/runbooks/setup-hermes-agent.md
- New project workflow → wiki/workflows/github-issue-routing.md
- New agent behavior rule → wiki/roles/project-coordinator.md
```

---

## 16. Lint and Verification

### 16.1 Required Lint Rules

```yaml
rules:
  - id: required-frontmatter
    severity: error
    description: Every wiki page must include valid YAML frontmatter.

  - id: required-source-refs
    severity: error
    description: Every non-draft page must include source_refs.

  - id: required-owner
    severity: error
    description: Every page must have an owner.

  - id: stale-page
    severity: warning
    description: Pages not verified in 30 days should be marked stale.

  - id: broken-wikilink
    severity: warning
    description: Wikilinks must point to existing pages.

  - id: duplicate-page-id
    severity: error
    description: Page IDs must be globally unique.

  - id: invalid-page-type
    severity: error
    description: Page type must be listed in SCHEMA.md.

  - id: no-secret-pattern
    severity: error
    description: Wiki pages and raw ingested sources must not contain secrets.
```

### 16.2 Secret Patterns

Basic deny patterns:

```txt
.env
*.pem
*.key
id_rsa
PRIVATE KEY
BEGIN OPENSSH PRIVATE KEY
api_key=
access_token=
refresh_token=
password=
DATABASE_URL=
HERMES_9ROUTER_API_KEY
```

### 16.3 Daily Wiki Health Digest

The project-coordinator can summarize daily status:

```txt
- New sources ingested
- Pages created
- Pages updated
- Lint errors
- Stale pages
- Missing source references
- Open patch proposals
- Recommended next actions
```

---

## 17. Role Policy

| Role | Read | Propose Patch | Direct Write | Approve |
|---|---:|---:|---:|---:|
| manager | yes | no | no | no |
| project-coordinator | yes | yes | limited | no |
| technical-lead | yes | yes | yes | yes |
| developer-backend | yes | yes | limited module pages | no |
| developer-frontend | yes | yes | limited frontend pages | no |
| devops | yes | yes | runbook/error pages | no |
| qa-tester | yes | yes | qa/lint/test pages | no |
| designer | yes | yes | design pages | no |
| account-manager | yes | yes | customer/project summary pages | no |

Project Coordinator restrictions:

```txt
- Can write handoff, status, digest, issue summary.
- Cannot make final technical decisions.
- Cannot mark work as done without acceptance evidence.
- Cannot bypass GitHub issue/project pipeline.
- Must escalate architecture changes to technical-lead.
```

---

## 18. Docker Compose MVP

```yaml
services:
  hermes-brain-api:
    build:
      context: ./services/hermes-brain-api
    container_name: hermes-brain-api
    ports:
      - "9715:9715"
    environment:
      HERMES_BRAIN_PATH: /data/hermes-brain
      DATABASE_URL: postgresql://hermes:hermes@postgres:5432/hermes_brain
      REDIS_URL: redis://redis:6379
      QDRANT_URL: http://qdrant:6333
      QDRANT_ENABLED: "false"
    volumes:
      - ./data/hermes-brain:/data/hermes-brain
    depends_on:
      - postgres
      - redis

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: hermes_brain
      POSTGRES_USER: hermes
      POSTGRES_PASSWORD: hermes
    volumes:
      - hermes_brain_pg:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - hermes_brain_redis:/data

  qdrant:
    image: qdrant/qdrant:latest
    profiles:
      - qdrant
    volumes:
      - hermes_brain_qdrant:/qdrant/storage

volumes:
  hermes_brain_pg:
  hermes_brain_redis:
  hermes_brain_qdrant:
```

---

## 19. Hermes Config Integration

Example environment:

```env
HERMES_BRAIN_API_URL=http://localhost:9715
HERMES_BRAIN_PATH=/opt/data/hermes-brain
WIKI_PATH=/opt/data/hermes-brain
HERMES_BRAIN_MODE=agentic_wiki
HERMES_BRAIN_QDRANT_ENABLED=false
HERMES_BRAIN_REDIS_URL=redis://redis:6379
```

Example MCP config:

```yaml
mcp:
  servers:
    hermes-brain:
      command: python
      args:
        - -m
        - hermes_brain_mcp
      env:
        HERMES_BRAIN_API_URL: http://localhost:9715
```

---

## 20. Migration Plan from RAG

### Step 1: Keep Old Tool Names Temporarily

Do not remove old tool names immediately.

```txt
project_rag_search        -> wiki_recall
project_rag_context_pack  -> wiki_context_pack
project_rag_index         -> wiki_ingest_source
```

### Step 2: Move Raw Chunk Indexing to Wiki Page Indexing

Old:

```txt
raw documents → chunks → embeddings → Qdrant
```

New:

```txt
raw documents → compiled wiki pages → page summaries → optional Qdrant
```

### Step 3: Keep Redis but Change Its Role

Old Redis role:

```txt
retrieval cache
```

New Redis role:

```txt
ingest queue
page write lock
lint queue
recent recall cache
```

### Step 4: Keep PostgreSQL but Use It for Metadata

PostgreSQL should track:

```txt
sources
pages
audit events
lint findings
patch proposals
```

### Step 5: Convert Existing RAG Docs into Wiki Pages

Initial sources:

```txt
SOUL.md
USER.md
MEMORY.md
HERMES_MULTI_AGENT_RAG_QDRANT_REDIS.md
Hermes setup docs
Hermes agent role profiles
GitHub issue workflow docs
Docker/Cloudflare/9Router runbooks
```

---

## 21. Implementation Roadmap

### Phase 0 — ADR and Skeleton

Owner: technical-lead + project-coordinator

Estimated work: 1–2 days

Deliverables:

```txt
- ADR-0001-use-agentic-wiki.md
- hermes-brain repo skeleton
- SCHEMA.md
- AGENTS.md
- index.md
- log.md
- templates/
```

Acceptance criteria:

```txt
- Repo exists.
- Schema exists.
- At least 6 templates exist.
- ADR explains why RAG becomes secondary.
```

### Phase 1 — Git-native Wiki MVP

Owner: developer-backend + devops

Estimated work: 3–5 days

Deliverables:

```txt
- Local markdown wiki store
- Read page
- Search page by title/path/frontmatter
- Update index.md
- Append log.md
- Basic lint script
```

Acceptance criteria:

```txt
- Agent can read SCHEMA.md, index.md, log.md.
- Agent can find a page without vector search.
- Broken frontmatter is detected.
- log.md receives append-only entries.
```

### Phase 2 — Hermes Brain API :9715

Owner: developer-backend

Estimated work: 5–7 days

Deliverables:

```txt
- /health
- /wiki/recall
- /wiki/pages/{page_id}
- /wiki/search
- /sources/ingest
- /lint/run
```

Acceptance criteria:

```txt
- API runs on port 9715.
- Concurrent writes to same page are locked.
- Every ingest creates audit event.
- Basic API contract tests pass.
```

### Phase 3 — MCP Bridge

Owner: developer-backend

Estimated work: 3–5 days

Deliverables:

```txt
- hermes_brain_mcp
- wiki_recall
- wiki_read_page
- wiki_search
- wiki_ingest_source
- wiki_propose_patch
- wiki_lint
- wiki_context_pack
```

Acceptance criteria:

```txt
- Hermes can call wiki_recall.
- Role parameter is enforced.
- Vietnamese query works.
- Result includes page IDs, summaries, warnings.
```

### Phase 4 — Ingestion Pipeline

Owner: developer-backend + project-coordinator

Estimated work: 5–7 days

Deliverables:

```txt
- Source registry
- Source hashing
- Source classification
- Source-to-summary compiler
- Related page update workflow
```

Acceptance criteria:

```txt
- At least 30 important sources are ingested.
- At least 20 wiki pages are generated or updated.
- No `.env`, token, API key, or secret file is indexed.
- Each generated page has source_refs.
```

### Phase 5 — Qdrant Secondary Index

Owner: developer-backend + devops

Estimated work: 3–5 days

Deliverables:

```txt
- Embedding provider interface
- Page summary indexing
- Metadata filters by role/project/type
- Reindex command
```

Acceptance criteria:

```txt
- Qdrant can be disabled without breaking wiki.
- Search returns wiki pages, not raw chunks.
- Metadata filter works by role, project, and type.
```

### Phase 6 — Lint, Verify, Daily Digest

Owner: qa-tester + project-coordinator + devops

Estimated work: 5 days

Deliverables:

```txt
- Lint rules
- Contradiction report
- Stale page report
- Daily wiki health digest
```

Acceptance criteria:

```txt
- Daily lint report is generated.
- Stale pages are flagged.
- Broken links are flagged.
- Missing source_refs are flagged.
- Project Coordinator can summarize wiki health without inventing status.
```

---

## 22. GitHub Issue Breakdown

Milestone:

```txt
Hermes Brain MVP
```

Labels:

```txt
type:memory
type:backend
type:devops
type:qa
type:docs
role:technical-lead
role:developer-backend
role:devops
role:qa-tester
role:project-coordinator
priority:p0
priority:p1
```

Issues:

```txt
[MEMORY] ADR: Adopt Agentic Wiki-first memory for Hermes
[MEMORY] Create hermes-brain repository skeleton
[MEMORY] Define SCHEMA.md and page templates
[BACKEND] Implement MarkdownPageRepository
[BACKEND] Implement wiki page frontmatter parser
[BACKEND] Implement index.md generator
[BACKEND] Implement append-only log.md writer
[BACKEND] Implement Hermes Brain API on port 9715
[BACKEND] Implement wiki_recall endpoint
[BACKEND] Implement source registry and hashing
[BACKEND] Implement source ingest pipeline
[BACKEND] Implement MCP bridge for wiki tools
[BACKEND] Add backward-compatible project_rag_* aliases
[DEVOPS] Add Docker Compose services for brain API, Postgres, Redis, Qdrant
[DEVOPS] Add volume strategy for /opt/data/hermes-brain
[QA] Add wiki lint rules
[QA] Add API contract tests
[QA] Add no-secret-ingestion tests
[QA] Add concurrent write lock tests
[DOCS] Write runbook for ingesting a new source
[DOCS] Write runbook for querying Hermes Brain
[DOCS] Write runbook for daily wiki health digest
```

---

## 23. Suggested Initial ADR

Path:

```txt
wiki/decisions/ADR-0001-use-agentic-wiki.md
```

Content:

```md
---
id: adr-0001-use-agentic-wiki
type: decision
status: accepted
owner: technical-lead
project: hermes-agent-workflow
related_roles:
  - technical-lead
  - developer-backend
  - devops
  - project-coordinator
source_refs:
  - raw/docs/hermes-rag-plan.md
confidence: high
last_verified: 2026-07-05
tags:
  - memory
  - agentic-wiki
  - rag-replacement
---

# ADR-0001: Use Agentic Wiki as Hermes Memory Layer

## Status

Accepted

## Context

Hermes Agent needs durable project memory across roles, sessions, workflows, issues, errors, and decisions. A RAG-first system retrieves raw chunks for every query, forcing agents to re-synthesize knowledge repeatedly. This causes inconsistent answers, repeated analysis, and weak long-term memory.

## Decision

Hermes will use Agentic Wiki as the primary persistent memory layer.

RAG/vector search remains available only as a secondary attention mechanism over compiled wiki pages or for handling sources that have not been compiled yet.

## Rationale

Agentic Wiki allows Hermes to compile raw sources once into durable, structured, cross-linked pages. Agents can recall, refine, verify, and update knowledge over time instead of repeatedly deriving it from raw retrieval chunks.

## Consequences

Positive:

- More consistent answers across agents.
- Better long-term memory.
- Easier audit and review.
- Better workflow reuse through runbooks and skill pages.

Negative:

- Requires wiki maintenance.
- Bad compilation can preserve wrong knowledge.
- Lint and verification become mandatory.

## Implementation

- Create `hermes-brain` Git repository.
- Add `AGENTS.md`, `SCHEMA.md`, `index.md`, and `log.md`.
- Build `hermes-brain-api` on port `9715`.
- Expose MCP tools such as `wiki_recall`, `wiki_read_page`, and `wiki_ingest_source`.
- Keep Qdrant optional and secondary.

## Related Pages

- [[architecture/memory-layer]]
- [[modules/hermes-brain-api]]
- [[modules/wiki-mcp-bridge]]
```

---

## 24. MVP Definition of Done

MVP is complete when:

```txt
- API runs on :9715.
- MCP tools can be called from Hermes.
- Wiki repo has Git history.
- At least 30 raw sources are ingested.
- At least 20 compiled wiki pages exist.
- All Hermes roles have role pages.
- ADR-0001 exists and is accepted.
- Ingest, query, lint, and write-back runbooks exist.
- Lint report can detect missing source_refs and broken links.
- Secret ingestion test passes.
- Redis lock prevents concurrent writes to the same page.
- PostgreSQL audit event is created for ingest/write/lint operations.
```

---

## 25. Recommended First Implementation Order

Follow this order exactly for lower risk:

```txt
1. Create hermes-brain repo.
2. Write ADR-0001.
3. Write SCHEMA.md and AGENTS.md.
4. Create templates.
5. Manually ingest 10 important documents.
6. Build MarkdownPageRepository.
7. Build index.md generator.
8. Build basic lint script.
9. Build Hermes Brain API.
10. Build wiki_recall MCP tool.
11. Add source ingest pipeline.
12. Add write-back proposal workflow.
13. Add PostgreSQL audit.
14. Add Redis locks.
15. Add Qdrant secondary index only after plain wiki recall works.
```

---

## 26. Codex / Claude Code Task Prompt

Use this prompt to start implementation:

```txt
You are implementing Hermes Brain — Agentic Wiki Memory Layer.

Read this file fully before editing.

Goal:
Build a Git-native Agentic Wiki system for Hermes Agent. The compiled Markdown wiki is the source of truth. Qdrant is optional and secondary. Redis is runtime state only. PostgreSQL stores metadata and audit records.

Start with Phase 0 and Phase 1 only:
1. Create the hermes-brain repository structure.
2. Add AGENTS.md, SCHEMA.md, index.md, log.md.
3. Add templates for decision, role, module, runbook, error, skill, workflow, lesson.
4. Implement a MarkdownPageRepository.
5. Implement YAML frontmatter parsing.
6. Implement page list/read/search by path/title/frontmatter.
7. Implement index.md generator.
8. Implement append-only log writer.
9. Implement basic lint for required frontmatter, missing source_refs, broken wikilinks, duplicate IDs, invalid page types, and secret patterns.

Constraints:
- Do not build Qdrant integration yet.
- Do not build a UI.
- Do not ingest secrets.
- Keep all changes small and testable.
- Add unit tests for parser, repository, index generator, and lint rules.
- Prefer simple filesystem-based implementation first.

Output:
- Code changes.
- Tests.
- README section explaining how to run lint and generate index.
```

---

## 27. Appendix: Suggested File Paths for Implementation Repo

If implementing inside a monorepo:

```txt
services/hermes-brain-api/
  pyproject.toml
  README.md
  src/hermes_brain/
    __init__.py
    config.py
    main.py
    domain/
      models.py
      page_types.py
    wiki/
      repository.py
      parser.py
      indexer.py
      links.py
      lint.py
      secret_scan.py
      log_writer.py
    api/
      routes_health.py
      routes_wiki.py
      routes_sources.py
      routes_lint.py
    tests/
      test_parser.py
      test_repository.py
      test_indexer.py
      test_lint.py

mcp/hermes-brain-mcp/
  pyproject.toml
  src/hermes_brain_mcp/
    __init__.py
    server.py
    client.py
    tools.py
```

---

## 28. Final Recommendation

Build Hermes Brain in three layers:

```txt
Layer 1: Git-native Markdown Wiki
Layer 2: API + MCP tools
Layer 3: Optional Qdrant semantic index
```

Do not start from vector search. Start from durable compiled knowledge, schema, lint, and role-aware recall.

The most important success criterion is not search speed. It is whether Hermes agents stop re-deriving the same project knowledge every time and start improving a shared durable brain over time.
