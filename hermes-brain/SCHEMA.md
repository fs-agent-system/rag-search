# Hermes Brain Schema

Hermes Brain stores durable knowledge as Markdown pages with YAML frontmatter. Raw sources are retained for verification, while compiled wiki pages are the primary knowledge surface for agents.

## Page Types

Supported `type` values:

- `overview`
- `architecture`
- `decision`
- `role`
- `module`
- `workflow`
- `runbook`
- `error`
- `lesson`
- `skill`
- `glossary`
- `query`
- `external-research`

## Required Frontmatter

Every compiled wiki page should include these fields:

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

- `id`
- `type`
- `status`
- `owner`
- `source_refs`
- `confidence`
- `last_verified`

## Status Values

- `draft`: proposed or incomplete knowledge.
- `active`: currently valid operational knowledge.
- `accepted`: accepted decision or approved policy.
- `deprecated`: retained for historical context but should not guide new work.
- `stale`: likely outdated and requiring verification before use.

## Confidence Values

- `high`: source-backed and recently verified.
- `medium`: source-backed but may need review.
- `low`: incomplete, weakly sourced, or stale.

## Section Conventions

Use page-type templates from `templates/` as the canonical section layout. Preserve existing rationale and history when updating pages.

## Link Conventions

Use wiki links for compiled pages:

```md
[[architecture/memory-layer]]
[[decisions/ADR-0001-use-agentic-wiki]]
```

Use repository-relative paths for raw sources:

```md
raw/docs/hermes-rag-plan.md
```

## Lint Rules

Minimum lint expectations:

1. Required frontmatter fields are present.
2. `type`, `status`, and `confidence` use allowed values.
3. Every compiled page has at least one `source_refs` entry unless explicitly marked as draft.
4. `last_verified` uses `YYYY-MM-DD` format.
5. Wiki links should target existing compiled pages when possible.
6. Raw source paths should not reference secrets, credentials, `.env` files, or personal sensitive data.
