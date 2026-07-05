# Hermes Brain Schema

Hermes Brain stores durable knowledge as Markdown pages with YAML frontmatter. Raw sources are retained for verification, while compiled wiki pages are the primary knowledge surface for agents.

This schema is standardized from `HERMES_AGENTIC_WIKI_IMPLEMENTATION_PLAN.md` sections `6. Wiki Page Types` and `7. Templates`, with the required metadata expanded for consistent indexing, verification, and cross-linking.

## Page Types

Supported `type` values:

- `overview`: high-level entry point for a product, subsystem, project, or domain.
- `architecture`: structural design, system boundaries, integrations, and technical constraints.
- `decision`: ADR-style decision record describing context, decision, rationale, and consequences.
- `role`: agent or human role definition, responsibilities, permissions, and handoff rules.
- `module`: functional or technical module documentation.
- `workflow`: repeatable process with triggers, inputs, steps, outputs, and handoffs.
- `runbook`: operational procedure used to execute, verify, or recover a system task.
- `error`: known error pattern with symptoms, root cause, fix, prevention, and related runbooks.
- `lesson`: reusable learning from an incident, delivery event, or project experience.
- `skill`: callable capability definition with trigger, inputs, constraints, and outputs.
- `query`: reusable query intent and recommended context pack for future recall.
- `glossary`: canonical term or concept definition.

## Standard Frontmatter

Every compiled wiki page and every page template must include this minimum YAML frontmatter schema:

```yaml
---
id: unique-page-id
title: Human Readable Title
type: decision
status: draft
owner: technical-lead
source_refs:
  - raw/docs/example.md
related_pages:
  - "[[architecture/example]]"
confidence: medium
created_at: 2026-07-05
updated_at: 2026-07-05
last_verified: 2026-07-05
---
```

## Required Frontmatter Fields

- `id`: stable unique identifier for the page. Prefer lowercase kebab-case, with ADR IDs for decisions.
- `title`: human-readable title matching or closely aligning with the first H1 heading.
- `type`: one of the supported page types listed above.
- `status`: lifecycle state for the page.
- `owner`: role accountable for keeping the page correct.
- `source_refs`: repository-relative raw or authoritative source paths used to support the page.
- `related_pages`: wiki links to related compiled pages.
- `confidence`: confidence level for the compiled knowledge.
- `created_at`: date the page was first created, using `YYYY-MM-DD`.
- `updated_at`: date the page was last materially updated, using `YYYY-MM-DD`.
- `last_verified`: date the page was last checked against sources, using `YYYY-MM-DD`.

## Allowed Status Values

- `draft`: proposed or incomplete knowledge.
- `active`: currently valid operational knowledge.
- `accepted`: accepted decision or approved policy.
- `deprecated`: retained for historical context but should not guide new work.
- `stale`: likely outdated and requiring verification before use.

## Allowed Confidence Values

- `high`: source-backed and recently verified.
- `medium`: source-backed but may need review.
- `low`: incomplete, weakly sourced, or stale.

## Page Type Section Conventions

Use page-type templates from `templates/` as the canonical section layout. Preserve existing rationale and history when updating pages.

Recommended sections by type:

| Type | Required or recommended sections |
| --- | --- |
| `overview` | Summary, Scope, Key Pages, Current State, Open Questions |
| `architecture` | Context, Components, Data Flow, Interfaces, Constraints, Failure Modes, Related Decisions |
| `decision` | Status, Context, Decision, Rationale, Consequences, Related Pages, Verification |
| `role` | Mission, Responsibilities, Allowed Actions, Forbidden Actions, Required Inputs, Required Outputs, Handoff Rules, Related Workflows |
| `module` | Purpose, Responsibilities, Non-responsibilities, Interfaces, Data Model, Dependencies, Failure Modes, Related Pages |
| `workflow` | Purpose, Trigger, Inputs, Steps, Outputs, Handoff Rules, Related Pages |
| `runbook` | When to Use, Prerequisites, Steps, Verification, Rollback, Common Errors, Related Pages |
| `error` | Symptoms, Root Cause, Fix, Verification, Prevention, Related Runbooks |
| `lesson` | Situation, What Happened, Lesson Learned, Recommended Future Action, Evidence, Related Pages |
| `skill` | When to Use, Inputs, Steps, Output, Constraints, Evidence, Related Pages |
| `query` | User Intent, Recommended Pages, Context Pack, Verification Notes, Related Pages |
| `glossary` | Definition, Also Known As, Context, Examples, Related Pages |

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
3. `created_at`, `updated_at`, and `last_verified` use `YYYY-MM-DD` format.
4. Every compiled page has at least one `source_refs` entry unless explicitly marked as `draft`.
5. `related_pages` is present and uses wiki-link strings when populated.
6. Wiki links should target existing compiled pages when possible.
7. Raw source paths should not reference secrets, credentials, `.env` files, or personal sensitive data.
