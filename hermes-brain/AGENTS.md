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
