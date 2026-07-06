# Legacy Hermes Multi-Agent RAG System

> **Legacy:** This document describes the older Qdrant/Redis RAG compatibility design. Hermes Brain is now the primary memory workflow; use this document only for compatibility or migration context.

> Tài liệu triển khai hệ thống RAG cho Hermes Agent với nhiều role, sử dụng **Qdrant + Redis**, có lớp chuyển đổi văn bản **tiếng Việt → tiếng Anh** để tối ưu truy xuất tri thức và hỗ trợ Codex tiếp tục lập kế hoạch phát triển.

---

## 1. Mục tiêu

Xây dựng một hệ thống RAG độc lập cho Hermes Agent để nhiều agent theo role có thể truy xuất tri thức dự án một cách có kiểm soát.

Hệ thống cần hỗ trợ các role:

- `project-coordinator`
- `technical-lead`
- `developer-backend`
- `developer-frontend`
- `qa-tester`
- `devops`
- `designer`
- `account-manager`

Mục tiêu chính:

1. Cho phép agent tìm đúng context từ tài liệu, source code, issue, log, schema, design note và roadmap.
2. Giảm token khi làm việc với codebase lớn.
3. Hạn chế hallucination bằng cách trả về context có nguồn rõ ràng.
4. Phân quyền truy xuất context theo role.
5. Hỗ trợ workflow tiếng Việt của người dùng, nhưng chuyển hóa sang tiếng Anh để tăng chất lượng embedding, truy xuất và lập kế hoạch bằng model.
6. Tích hợp được qua MCP tool hoặc HTTP API.
7. Có thể mở rộng cho multi-project, multi-workspace, multi-agent runtime.

---

## 2. Định nghĩa hệ thống

### 2.1 RAG trong Hermes Agent là gì?

RAG, viết tắt của **Retrieval-Augmented Generation**, là lớp truy xuất tri thức giúp agent tìm dữ liệu liên quan trước khi trả lời, lập kế hoạch hoặc thực hiện task.

Luồng không có RAG:

```text
User Prompt
  → Hermes Agent
  → Model AI tự suy luận dựa trên prompt hiện tại
```

Luồng có RAG:

```text
User Prompt
  → Hermes Agent
  → RAG Search
  → Context Pack
  → Model AI trả lời / lập kế hoạch / tạo task dựa trên dữ liệu thật
```

RAG không thay thế Hermes Agent, MCP hay model gateway. RAG là **knowledge layer** đứng giữa agent và dữ liệu dự án.

---

## 3. Phạm vi hệ thống

### 3.1 Dữ liệu được index

| Nhóm dữ liệu | Có index không? | Ghi chú |
|---|---:|---|
| Markdown docs | Có | `README.md`, `docs/**/*.md`, plan, roadmap |
| Source code | Có | `.ts`, `.tsx`, `.js`, `.py`, `.cs`, `.gd`, `.go`, `.sql` |
| Docker / DevOps config | Có | `docker-compose.yml`, `Dockerfile`, `nginx.conf`, CI/CD |
| DB schema / migration | Có | SQL, TypeORM migration, Prisma schema nếu có |
| Agent profile | Có | `.agent`, `SKILL.md`, role prompt |
| GitHub Issues / PR | Có ở phase sau | Sync qua GitHub API hoặc MCP |
| Runtime logs | Có chọn lọc | Chỉ log đã lọc, không index toàn bộ log dài |
| Design docs | Có | UI spec, wireframe note, design tokens |
| Client brief / meeting note | Có | Phù hợp cho account-manager |
| `.env` thật | Không | Chỉ index `.env.example` |
| Secret / token / key | Không | Bắt buộc filter |
| Binary files | Không ở MVP | PDF/image xử lý ở phase sau |

### 3.2 Các hành vi chính

1. Index workspace theo project.
2. Chunk tài liệu và source code.
3. Dịch hoặc chuẩn hóa nội dung tiếng Việt sang tiếng Anh.
4. Tạo embedding.
5. Lưu vector và metadata vào Qdrant.
6. Dùng Redis để cache, queue job, lock indexing.
7. Search theo role, project, source type, path prefix.
8. Build context pack để agent sử dụng.
9. Expose qua HTTP API và MCP tool.

---

## 4. Kiến trúc tổng quan

```text
┌────────────────────────────────────────────────────────────┐
│ User / CLI / Codex / Claw3D / Hermes Dashboard              │
└───────────────────────────┬────────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────────┐
│ Hermes Agent Runtime                                       │
│ - technical-lead                                            │
│ - developer-backend                                         │
│ - developer-frontend                                        │
│ - qa-tester                                                 │
│ - devops                                                    │
│ - designer                                                  │
│ - account-manager                                           │
└───────────────────────────┬────────────────────────────────┘
                            │
                            │ MCP Tool / HTTP API
                            ▼
┌────────────────────────────────────────────────────────────┐
│ Hermes RAG API                                              │
│ - Auth / Role Policy                                        │
│ - Query Translator VI → EN                                  │
│ - Query Expander                                            │
│ - Retriever                                                 │
│ - Reranker                                                  │
│ - Context Pack Builder                                      │
└───────────────┬───────────────────────┬────────────────────┘
                │                       │
                ▼                       ▼
┌─────────────────────────┐   ┌──────────────────────────────┐
│ Qdrant                  │   │ Redis                        │
│ - vector storage         │   │ - cache                      │
│ - payload metadata       │   │ - indexing lock              │
│ - semantic search        │   │ - job queue                  │
└─────────────────────────┘   └──────────────────────────────┘
                ▲
                │
┌───────────────┴────────────────────────────────────────────┐
│ Indexing Worker                                             │
│ - workspace scanner                                         │
│ - secret scanner                                            │
│ - chunker                                                   │
│ - translator / normalizer                                   │
│ - embedding generator                                       │
│ - Qdrant upsert                                             │
└────────────────────────────────────────────────────────────┘
```

---

## 5. Thành phần kỹ thuật

### 5.1 RAG API

Khuyến nghị dùng **Python FastAPI** cho RAG core vì hệ sinh thái embedding, tokenizer và NLP tốt.

Nhiệm vụ:

- Nhận request search từ Hermes/MCP.
- Nhận request index workspace.
- Điều phối translator, retriever, reranker.
- Kiểm tra role policy.
- Trả context pack chuẩn hóa.

### 5.2 Qdrant

Dùng để lưu vector embedding và metadata payload.

Vai trò:

- Semantic search.
- Filter theo role, project, path, source type.
- Lưu metadata chunk.
- Hỗ trợ search theo collection hoặc payload.

### 5.3 Redis

Vai trò:

- Cache kết quả search.
- Cache bản dịch Việt → Anh.
- Cache embedding query.
- Lock khi indexing cùng project.
- Queue cho indexing job.
- Rate limit đơn giản.

### 5.4 MCP Bridge

MCP Bridge là lớp để Hermes Agent hoặc AI client gọi RAG như tool.

Tool đề xuất:

```text
project_rag_search
project_rag_context_pack
project_rag_index
project_rag_translate
```

### 5.5 Translation Gateway VI → EN

Đây là lớp quan trọng vì người dùng làm việc bằng tiếng Việt nhưng nhiều embedding model và model lập kế hoạch hoạt động tốt hơn với tiếng Anh.

Hệ thống không được mất nội dung tiếng Việt gốc. Mỗi chunk nên lưu cả:

```text
original_text
normalized_text_en
language
translation_status
```

---

## 6. Công nghệ đề xuất

| Thành phần | Công nghệ |
|---|---|
| RAG API | FastAPI |
| Worker | Python worker hoặc Celery/RQ ở phase sau |
| Vector DB | Qdrant |
| Cache / Queue | Redis |
| Embedding | multilingual embedding model hoặc English embedding sau translation |
| Translation | LLM local/API qua adapter riêng |
| MCP Bridge | TypeScript MCP SDK |
| Deployment | Docker Compose |
| Auth | API key nội bộ |
| Logs | JSON structured log |

---

## 7. Repository structure đề xuất

```text
hermes-rag-system/
├── README.md
├── docker-compose.yml
├── .env.example
├── apps/
│   ├── rag-api/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── rag_api/
│   │       ├── main.py
│   │       ├── config.py
│   │       ├── auth.py
│   │       ├── schemas.py
│   │       ├── role_policy.py
│   │       ├── translator.py
│   │       ├── embeddings.py
│   │       ├── retriever.py
│   │       ├── reranker.py
│   │       ├── context_pack.py
│   │       └── routers/
│   │           ├── health.py
│   │           ├── index.py
│   │           ├── search.py
│   │           ├── translate.py
│   │           └── admin.py
│   │
│   ├── rag-worker/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── rag_worker/
│   │       ├── scanner.py
│   │       ├── chunker.py
│   │       ├── secret_scanner.py
│   │       ├── indexing_job.py
│   │       └── sync_github.py
│   │
│   └── mcp-rag-bridge/
│       ├── package.json
│       ├── tsconfig.json
│       └── src/
│           ├── index.ts
│           ├── tools/
│           │   ├── rag-search.ts
│           │   ├── rag-context-pack.ts
│           │   ├── rag-index.ts
│           │   └── rag-translate.ts
│           └── clients/
│               └── rag-api-client.ts
│
├── config/
│   ├── role-policy.yml
│   ├── source-policy.yml
│   ├── glossary.vi-en.yml
│   └── chunking-policy.yml
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API.md
│   ├── ROLE_POLICY.md
│   ├── VI_TO_EN_PIPELINE.md
│   └── DEPLOYMENT.md
│
├── scripts/
│   ├── wiki-recall.sh
│   ├── wiki-search.sh
│   ├── wiki-ingest-source.sh
│   ├── wiki-lint.sh
│   └── wiki-verify-claim.sh
└── legacy/
    └── scripts/
        ├── legacy-rag-index-workspace.sh
        ├── legacy-rag-search.sh
        └── legacy-rag-reset-qdrant.sh
```

> Hermes Brain workflows should use the `wiki-*` scripts first. The `legacy-rag-*` scripts are compatibility wrappers that print deprecation warnings before calling old RAG/Qdrant endpoints.

---

## 8. Role policy

### 8.1 Nguyên tắc phân quyền

Mỗi role chỉ được truy xuất context phù hợp với nhiệm vụ của role đó.

Phân quyền không chỉ dựa trên tên role, mà nên dựa trên:

- `project_id`
- `workspace_id`
- `role`
- `source_type`
- `path_prefix`
- `security_level`
- `allow_sensitive`

### 8.2 Role scope

| Role | Quyền truy xuất chính | Không nên truy xuất |
|---|---|---|
| `technical-lead` | Architecture, docs, all source, roadmap, issue, decision log | Secret thật, private credential |
| `developer-backend` | Backend source, API docs, DB schema, migration, service config | Client-only notes, account finance, secret |
| `developer-frontend` | Frontend source, UI docs, route, component, API contract | DB credential, infra secret |
| `qa-tester` | Requirements, acceptance criteria, test cases, bug report, API contract | Secret, private account note |
| `devops` | Docker, Nginx, CI/CD, deployment, logs, env example, infra docs | Raw secret, private client notes |
| `designer` | Design docs, UI spec, brand guideline, component design, user flow | Backend internals unless explicitly allowed |
| `account-manager` | Client brief, requirements, roadmap, delivery status, release note | Source code, infra config, credential |

### 8.3 `role-policy.yml` mẫu

```yaml
roles:
  technical-lead:
    allowed_source_types:
      - docs
      - source
      - architecture
      - issue
      - roadmap
      - db_schema
      - devops_config
      - design
      - client_brief
    denied_security_levels:
      - secret
    max_top_k: 20
    max_context_tokens: 12000

  developer-backend:
    allowed_source_types:
      - docs
      - source
      - backend_source
      - api_contract
      - db_schema
      - migration
      - issue
    allowed_path_prefixes:
      - backend/
      - server/
      - services/
      - packages/
      - docs/api/
      - docs/backend/
      - migrations/
    denied_security_levels:
      - secret
    max_top_k: 12
    max_context_tokens: 8000

  developer-frontend:
    allowed_source_types:
      - docs
      - source
      - frontend_source
      - ui_spec
      - api_contract
      - design
      - issue
    allowed_path_prefixes:
      - frontend/
      - web/
      - app/
      - src/components/
      - docs/ui/
      - docs/frontend/
    denied_security_levels:
      - secret
    max_top_k: 12
    max_context_tokens: 8000

  qa-tester:
    allowed_source_types:
      - docs
      - requirements
      - acceptance_criteria
      - test_case
      - bug_report
      - api_contract
      - issue
    denied_security_levels:
      - secret
      - credential
    max_top_k: 10
    max_context_tokens: 7000

  devops:
    allowed_source_types:
      - docs
      - devops_config
      - deployment
      - ci_cd
      - log
      - env_example
      - architecture
    allowed_path_prefixes:
      - docker/
      - nginx/
      - infra/
      - deploy/
      - .github/workflows/
      - docs/deploy/
    denied_security_levels:
      - secret
    max_top_k: 15
    max_context_tokens: 9000

  designer:
    allowed_source_types:
      - design
      - ui_spec
      - user_flow
      - brand_guideline
      - frontend_source
      - docs
    denied_security_levels:
      - secret
      - credential
    max_top_k: 10
    max_context_tokens: 7000

  account-manager:
    allowed_source_types:
      - client_brief
      - requirements
      - roadmap
      - release_note
      - delivery_status
      - meeting_note
      - docs
    denied_source_types:
      - source
      - db_schema
      - devops_config
      - log
    denied_security_levels:
      - secret
      - credential
      - internal_only
    max_top_k: 8
    max_context_tokens: 5000
```

---

## 9. Source policy

### 9.1 Source type chuẩn

```text
docs
source
backend_source
frontend_source
architecture
api_contract
db_schema
migration
devops_config
deployment
ci_cd
log
design
ui_spec
user_flow
brand_guideline
client_brief
requirements
roadmap
release_note
meeting_note
issue
bug_report
test_case
acceptance_criteria
env_example
```

### 9.2 Security level chuẩn

```text
public
internal
internal_only
restricted
secret
credential
```

### 9.3 `source-policy.yml` mẫu

```yaml
rules:
  - match:
      path_glob: "**/.env"
    action: deny
    security_level: secret

  - match:
      path_glob: "**/.env.example"
    action: allow
    source_type: env_example
    security_level: internal

  - match:
      path_glob: "**/docker-compose*.yml"
    action: allow
    source_type: devops_config
    security_level: internal

  - match:
      path_glob: "**/nginx/**/*.conf"
    action: allow
    source_type: devops_config
    security_level: internal

  - match:
      path_glob: "**/docs/design/**/*.md"
    action: allow
    source_type: design
    security_level: internal

  - match:
      path_glob: "**/docs/client/**/*.md"
    action: allow
    source_type: client_brief
    security_level: restricted

  - match:
      path_glob: "**/migrations/**/*"
    action: allow
    source_type: migration
    security_level: internal

  - match:
      path_glob: "**/*.sql"
    action: allow
    source_type: db_schema
    security_level: internal
```

---

## 10. Vietnamese → English translation pipeline

### 10.1 Lý do cần pipeline này

Người dùng giao tiếp bằng tiếng Việt, nhưng hệ thống RAG cần truy xuất tốt trên cả tài liệu tiếng Việt, tiếng Anh và source code.

Vì vậy mỗi query tiếng Việt cần được chuyển thành query tiếng Anh có kiểm soát.

Ví dụ:

```text
Input VI:
"Tìm tài liệu cấu hình Hermes Agent để tích hợp Claw3D qua Docker Compose"

Output EN:
"Find documentation for configuring Hermes Agent to integrate Claw3D through Docker Compose"
```

Hệ thống vẫn giữ query gốc tiếng Việt để:

- audit
- hiển thị lại cho người dùng
- search hybrid song song
- debug chất lượng retrieval

### 10.2 Nguyên tắc dịch

Không dịch mù toàn bộ. Cần giữ nguyên các thuật ngữ kỹ thuật và tên riêng.

Không dịch:

```text
Hermes Agent
Claw3D
Qdrant
Redis
Docker Compose
MCP
RAG
9Router
Headroom
Godot
NestJS
FastAPI
GitHub Issues
CI/CD
API Gateway
Technical Lead
Backend
Frontend
DevOps
QA
```

### 10.3 `glossary.vi-en.yml` mẫu

```yaml
preserve_terms:
  - Hermes Agent
  - Claw3D
  - Qdrant
  - Redis
  - Docker Compose
  - MCP
  - RAG
  - 9Router
  - Headroom
  - Godot
  - NestJS
  - FastAPI
  - GitHub Issues
  - CI/CD
  - API Gateway

translations:
  "tài liệu triển khai": "deployment documentation"
  "kế hoạch phát triển": "development plan"
  "vai trò": "role"
  "nhiệm vụ": "task"
  "kiến trúc hệ thống": "system architecture"
  "truy xuất tri thức": "knowledge retrieval"
  "ngữ cảnh": "context"
  "phân quyền": "access control"
  "kiểm thử": "testing"
  "triển khai": "deployment"
  "vận hành": "operation"
  "khách hàng": "client"
  "yêu cầu khách hàng": "client requirements"
```

### 10.4 API dịch văn bản

Endpoint:

```http
POST /v1/translate/vi-to-en
```

Request:

```json
{
  "text": "Tìm các tài liệu triển khai Qdrant và Redis cho Hermes Agent",
  "mode": "query",
  "preserve_terms": true
}
```

Response:

```json
{
  "source_language": "vi",
  "target_language": "en",
  "original_text": "Tìm các tài liệu triển khai Qdrant và Redis cho Hermes Agent",
  "translated_text": "Find deployment documentation for Qdrant and Redis for Hermes Agent",
  "preserved_terms": ["Qdrant", "Redis", "Hermes Agent"],
  "confidence": 0.92
}
```

### 10.5 Prompt cho translator

Dùng prompt này cho LLM translator adapter.

```text
You are a technical translation layer for a multi-agent RAG system.
Translate Vietnamese technical text into concise English for retrieval.

Rules:
1. Preserve product names, project names, framework names, API names, file names, ports, commands, and code identifiers.
2. Do not explain. Return only the translated English text.
3. Keep the meaning precise for software engineering and DevOps contexts.
4. Preserve role names such as technical-lead, developer-backend, developer-frontend, qa-tester, devops, designer, account-manager.
5. Preserve terms: Hermes Agent, Claw3D, Qdrant, Redis, Docker Compose, MCP, RAG, 9Router, Headroom, Godot, NestJS, FastAPI, GitHub Issues, CI/CD.
6. If the input is already English, return it unchanged.
```

### 10.6 Query normalization flow

```text
User query VI
  → detect language
  → normalize whitespace
  → preserve technical terms
  → translate VI → EN
  → expand query with synonyms
  → embed English query
  → optionally embed original Vietnamese query
  → search Qdrant
  → rerank
  → return context pack
```

### 10.7 Index-time translation

Khi index tài liệu tiếng Việt, lưu cả bản gốc và bản dịch.

```json
{
  "chunk_text_original": "Tài liệu triển khai Hermes Agent với Docker Compose...",
  "chunk_text_en": "Deployment documentation for Hermes Agent with Docker Compose...",
  "language": "vi",
  "translation_status": "translated"
}
```

Với source code, không cần dịch code. Chỉ nên dịch comment/docstring nếu cần.

---

## 11. Qdrant data design

### 11.1 Collection strategy

Khuyến nghị MVP dùng một collection chính:

```text
hermes_rag_chunks
```

Filter bằng metadata payload.

Khi scale lớn, có thể tách theo project:

```text
hermes_rag_{project_id}
```

### 11.2 Vector strategy

MVP:

```text
1 dense vector / chunk
```

Phase sau:

```text
dense vector + sparse vector + keyword index
```

### 11.3 Payload schema

```json
{
  "chunk_id": "sha256(project:path:chunk_index:content_hash)",
  "project_id": "claw3d-hermes",
  "workspace_id": "main-workspace",
  "source_type": "docs",
  "security_level": "internal",
  "role_scopes": ["technical-lead", "developer-backend", "devops"],
  "path": "docs/deployment/HERMES_QDRANT_REDIS.md",
  "file_name": "HERMES_QDRANT_REDIS.md",
  "file_ext": ".md",
  "language": "vi",
  "chunk_index": 0,
  "chunk_text_original": "...",
  "chunk_text_en": "...",
  "content_hash": "sha256...",
  "git_branch": "main",
  "git_commit": "abc123",
  "created_at": "2026-07-03T00:00:00Z",
  "updated_at": "2026-07-03T00:00:00Z",
  "tags": ["rag", "deployment", "qdrant", "redis"]
}
```

### 11.4 Filter theo role

Ví dụ filter logic:

```json
{
  "must": [
    { "key": "project_id", "match": { "value": "claw3d-hermes" } },
    { "key": "role_scopes", "match": { "any": ["developer-backend"] } }
  ],
  "must_not": [
    { "key": "security_level", "match": { "any": ["secret", "credential"] } }
  ]
}
```

---

## 12. Redis design

### 12.1 Key naming

```text
rag:translation:{hash}
rag:embedding:{hash}
rag:search:{project_id}:{role}:{query_hash}
rag:index:lock:{project_id}
rag:index:job:{job_id}
rag:rate-limit:{api_key}
rag:feedback:{query_id}
```

### 12.2 Cache TTL đề xuất

| Key | TTL |
|---|---:|
| Translation cache | 7 ngày |
| Query embedding cache | 7 ngày |
| Search result cache | 15 phút |
| Context pack cache | 15 phút |
| Index lock | 30 phút |
| Rate limit | 1 phút |

### 12.3 Redis queue MVP

MVP có thể dùng list đơn giản:

```text
LPUSH rag:index:queue {job_json}
BRPOP rag:index:queue 0
```

Phase sau có thể chuyển sang BullMQ, RQ hoặc Celery.

---

## 13. API contract

### 13.1 Health check

```http
GET /v1/health
```

Response:

```json
{
  "status": "ok",
  "service": "hermes-rag-api",
  "qdrant": "ok",
  "redis": "ok",
  "version": "0.1.0"
}
```

---

### 13.2 Index workspace

```http
POST /v1/index/workspace
```

Request:

```json
{
  "project_id": "claw3d-hermes",
  "workspace_id": "main-workspace",
  "workspace_path": "/workspace",
  "force_recreate": false,
  "include_patterns": ["**/*.md", "**/*.ts", "**/*.py", "**/*.yml"],
  "exclude_patterns": ["**/node_modules/**", "**/.git/**", "**/.env"],
  "translate_vi_to_en": true
}
```

Response:

```json
{
  "job_id": "idx_01HERMESRAG",
  "status": "queued",
  "project_id": "claw3d-hermes"
}
```

---

### 13.3 Search

```http
POST /v1/rag/search
```

Request:

```json
{
  "project_id": "claw3d-hermes",
  "workspace_id": "main-workspace",
  "role": "technical-lead",
  "query": "Tìm kiến trúc RAG cho Hermes Agent dùng Qdrant và Redis",
  "query_language": "vi",
  "top_k": 8,
  "source_types": ["docs", "architecture", "devops_config"],
  "path_prefixes": ["docs/"],
  "translate_query": true,
  "include_original_text": true,
  "include_translated_text": true
}
```

Response:

```json
{
  "query_id": "qry_01HERMESRAG",
  "project_id": "claw3d-hermes",
  "role": "technical-lead",
  "query_original": "Tìm kiến trúc RAG cho Hermes Agent dùng Qdrant và Redis",
  "query_en": "Find the RAG architecture for Hermes Agent using Qdrant and Redis",
  "results": [
    {
      "chunk_id": "chk_abc123",
      "score": 0.86,
      "source_type": "architecture",
      "security_level": "internal",
      "path": "docs/ARCHITECTURE.md",
      "chunk_index": 2,
      "text": "...",
      "text_en": "...",
      "metadata": {
        "git_branch": "main",
        "git_commit": "abc123",
        "tags": ["rag", "qdrant", "redis"]
      }
    }
  ]
}
```

---

### 13.4 Context pack

```http
POST /v1/rag/context-pack
```

Request:

```json
{
  "project_id": "claw3d-hermes",
  "workspace_id": "main-workspace",
  "role": "developer-backend",
  "task": "Lập kế hoạch implement API search RAG cho Hermes Agent",
  "query_language": "vi",
  "max_context_tokens": 8000,
  "top_k": 10,
  "required_source_types": ["docs", "api_contract", "backend_source"]
}
```

Response:

```json
{
  "context_pack_id": "ctx_01HERMESRAG",
  "role": "developer-backend",
  "task_original": "Lập kế hoạch implement API search RAG cho Hermes Agent",
  "task_en": "Create an implementation plan for the RAG search API for Hermes Agent",
  "context": "[CONTEXT 1]\nPath: docs/API.md\nSource Type: api_contract\nScore: 0.84\n...",
  "sources": [
    {
      "path": "docs/API.md",
      "chunk_index": 1,
      "score": 0.84
    }
  ],
  "policy": {
    "must_cite_sources": true,
    "forbidden_actions": ["expose_secret", "write_env_file"]
  }
}
```

---

### 13.5 Feedback

```http
POST /v1/rag/feedback
```

Request:

```json
{
  "query_id": "qry_01HERMESRAG",
  "role": "technical-lead",
  "rating": "good",
  "selected_chunk_ids": ["chk_abc123"],
  "comment": "Context đúng với task triển khai."
}
```

---

## 14. MCP tool contract

### 14.1 `project_rag_search`

Input:

```json
{
  "projectId": "claw3d-hermes",
  "role": "technical-lead",
  "query": "Tìm tài liệu kiến trúc RAG",
  "topK": 8,
  "sourceTypes": ["docs", "architecture"]
}
```

Output dạng text cho model:

```text
Query Original: Tìm tài liệu kiến trúc RAG
Query English: Find RAG architecture documentation
Role: technical-lead

[Result 1]
Path: docs/ARCHITECTURE.md
Source Type: architecture
Score: 0.86
Content:
...
```

### 14.2 `project_rag_context_pack`

Dùng khi agent cần plan hoặc code task lớn.

Input:

```json
{
  "projectId": "claw3d-hermes",
  "role": "developer-backend",
  "task": "Thiết kế API cho RAG search",
  "maxContextTokens": 8000
}
```

Output:

```text
<CONTEXT_PACK>
...
</CONTEXT_PACK>
```

### 14.3 `project_rag_translate`

Input:

```json
{
  "text": "Tạo API truy xuất tài liệu theo role",
  "targetLanguage": "en"
}
```

Output:

```text
Create an API to retrieve documents by role
```

---

## 15. Chunking strategy

### 15.1 Markdown docs

Chunk theo heading.

Ưu tiên:

```text
# H1
## H2
### H3
```

Metadata cần lưu:

```json
{
  "heading_path": ["Architecture", "RAG API", "Search Flow"]
}
```

### 15.2 Source code

MVP có thể chunk theo số ký tự.

Phase sau nên chunk theo symbol:

- function
- class
- interface
- module
- route handler
- service method

Metadata:

```json
{
  "language": "typescript",
  "symbol_name": "searchRagContext",
  "symbol_type": "function"
}
```

### 15.3 Config files

Chunk theo block logic:

- service trong Docker Compose
- server block trong Nginx
- job trong GitHub Actions
- env group trong `.env.example`

### 15.4 Chunk size đề xuất

| Loại file | Chunk size | Overlap |
|---|---:|---:|
| Markdown | 1200–2000 chars | 150–250 chars |
| Source code | 1500–2500 chars | 200–300 chars |
| Config | 800–1600 chars | 100–200 chars |
| Logs | 1000–2000 chars | 100 chars |

---

## 16. Retrieval flow

```text
1. Receive query
2. Validate API key
3. Validate role
4. Detect query language
5. Translate VI → EN if needed
6. Normalize query
7. Build Qdrant filter from role policy
8. Embed query
9. Search Qdrant
10. Optional keyword/hybrid search
11. Rerank results
12. Remove duplicated chunks
13. Apply token budget
14. Build context pack
15. Return results
```

### 16.1 Search scoring

MVP:

```text
final_score = vector_score
```

Phase sau:

```text
final_score =
  0.60 * vector_score
+ 0.20 * keyword_score
+ 0.10 * path_boost
+ 0.10 * role_scope_boost
```

### 16.2 Path boost ví dụ

| Query chứa | Boost path/source |
|---|---|
| docker, compose, nginx, deploy | devops config |
| api, controller, service, database | backend |
| component, page, route, ui | frontend/design |
| test, bug, acceptance | QA docs |
| client, requirement, roadmap | account-manager docs |

---

## 17. Indexing flow

```text
1. Receive index job
2. Lock project in Redis
3. Scan workspace
4. Apply source policy
5. Exclude secrets and ignored directories
6. Read file
7. Detect language
8. Chunk content
9. Translate VI → EN if needed
10. Generate embedding
11. Upsert to Qdrant
12. Store indexing report
13. Release lock
```

### 17.1 Ignored directories

```text
.git
node_modules
dist
build
.next
.nuxt
.venv
vendor
__pycache__
coverage
.tmp
.cache
```

### 17.2 Ignored files

```text
.env
*.pem
*.key
*.crt
*.p12
*.sqlite
*.db
*.zip
*.tar
*.gz
```

### 17.3 Secret patterns

```text
API_KEY=
SECRET=
TOKEN=
PASSWORD=
PRIVATE_KEY
OPENAI_API_KEY
ANTHROPIC_API_KEY
OPENROUTER_API_KEY
GITHUB_TOKEN
DATABASE_URL=
REDIS_PASSWORD=
```

Nếu phát hiện secret, file hoặc chunk phải bị skip.

---

## 18. Docker Compose MVP

```yaml
services:
  qdrant:
    image: qdrant/qdrant:latest
    container_name: hermes-rag-qdrant
    ports:
      - "6333:6333"
    volumes:
      - ./data/qdrant:/qdrant/storage
    networks:
      - hermes-rag-network

  redis:
    image: redis:7-alpine
    container_name: hermes-rag-redis
    command: ["redis-server", "--appendonly", "yes"]
    ports:
      - "6379:6379"
    volumes:
      - ./data/redis:/data
    networks:
      - hermes-rag-network

  rag-api:
    build:
      context: ./legacy/rag-api
      dockerfile: Dockerfile
    container_name: hermes-rag-api
    ports:
      - "9715:9715"
    environment:
      RAG_API_PORT: "9715"
      QDRANT_URL: "http://qdrant:6333"
      REDIS_URL: "redis://redis:6379/0"
      QDRANT_COLLECTION: "hermes_rag_chunks"
      WORKSPACE_ROOT: "/workspace"
      ROLE_POLICY_PATH: "/config/shared/role-policy.yml"
      SOURCE_POLICY_PATH: "/config/legacy-rag/source-policy.yml"
      GLOSSARY_PATH: "/config/shared/glossary.vi-en.yml"
      RAG_API_KEY: "change-me"
    volumes:
      - ./workspace:/workspace:ro
      - ./config:/config:ro
    depends_on:
      - qdrant
      - redis
    networks:
      - hermes-rag-network

  rag-worker:
    build:
      context: ./legacy/rag-worker
      dockerfile: Dockerfile
    container_name: hermes-rag-worker
    environment:
      QDRANT_URL: "http://qdrant:6333"
      REDIS_URL: "redis://redis:6379/0"
      QDRANT_COLLECTION: "hermes_rag_chunks"
      WORKSPACE_ROOT: "/workspace"
      ROLE_POLICY_PATH: "/config/shared/role-policy.yml"
      SOURCE_POLICY_PATH: "/config/legacy-rag/source-policy.yml"
      GLOSSARY_PATH: "/config/shared/glossary.vi-en.yml"
    volumes:
      - ./workspace:/workspace:ro
      - ./config:/config:ro
    depends_on:
      - qdrant
      - redis
    networks:
      - hermes-rag-network

networks:
  hermes-rag-network:
    driver: bridge
```

---

## 19. `.env.example`

```env
RAG_API_PORT=9715
RAG_API_KEY=change-me

QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=hermes_rag_chunks

REDIS_URL=redis://redis:6379/0

WORKSPACE_ROOT=/workspace
ROLE_POLICY_PATH=/config/shared/role-policy.yml
SOURCE_POLICY_PATH=/config/legacy-rag/source-policy.yml
GLOSSARY_PATH=/config/shared/glossary.vi-en.yml

TRANSLATION_PROVIDER=llm
TRANSLATION_MODEL=default
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=multilingual

MAX_CHUNK_CHARS=2000
CHUNK_OVERLAP_CHARS=250
DEFAULT_TOP_K=8
DEFAULT_MAX_CONTEXT_TOKENS=8000
```

---

## 20. Development roadmap cho Codex

### Phase 0 — Repository bootstrap

Deliverables:

```text
[ ] Create repository structure
[ ] Add docker-compose.yml
[ ] Add .env.example
[ ] Add config/shared/role-policy.yml
[ ] Add config/legacy-rag/source-policy.yml
[ ] Add config/shared/glossary.vi-en.yml
[ ] Add docs/ARCHITECTURE.md
[ ] Add docs/API.md
```

Acceptance criteria:

```text
[ ] docker compose config is valid
[ ] README explains how to start services
[ ] Config files are parseable YAML
```

---

### Phase 1 — RAG API MVP

Deliverables:

```text
[ ] FastAPI app
[ ] GET /v1/health
[ ] POST /v1/translate/vi-to-en
[ ] POST /v1/rag/search
[ ] POST /v1/rag/context-pack
[ ] API key middleware
[ ] Role policy loader
[ ] Redis connection check
[ ] Qdrant connection check
```

Acceptance criteria:

```text
[ ] Health returns qdrant and redis status
[ ] Search validates role
[ ] Search rejects forbidden source types
[ ] Context pack returns source paths
```

---

### Phase 2 — Indexing worker MVP

Deliverables:

```text
[ ] Workspace scanner
[ ] Source policy matcher
[ ] Secret scanner
[ ] Markdown chunker
[ ] Simple source code chunker
[ ] VI → EN translation cache
[ ] Embedding generator
[ ] Qdrant upsert
[ ] Redis indexing lock
```

Acceptance criteria:

```text
[ ] .env files are skipped
[ ] node_modules is skipped
[ ] Markdown files are indexed
[ ] Source code files are indexed
[ ] Chunks contain path, role scope, source type, security level
[ ] Re-index does not duplicate stale chunks
```

---

### Phase 3 — MCP bridge

Deliverables:

```text
[ ] TypeScript MCP server
[ ] Tool: project_rag_search
[ ] Tool: project_rag_context_pack
[ ] Tool: project_rag_translate
[ ] Tool: project_rag_index
[ ] Error handling
[ ] Timeout handling
```

Acceptance criteria:

```text
[ ] MCP server can call RAG API
[ ] Tool output is readable by model
[ ] Tool output includes path and score
[ ] Tool does not expose internal API key
```

---

### Phase 4 — Role-based retrieval

Deliverables:

```text
[ ] Policy filter builder for Qdrant
[ ] Source type filtering
[ ] Path prefix filtering
[ ] Security level blocking
[ ] max_top_k per role
[ ] max_context_tokens per role
```

Acceptance criteria:

```text
[ ] account-manager cannot retrieve source code
[ ] designer cannot retrieve secret/devops credential chunks
[ ] devops can retrieve docker/nginx/ci docs
[ ] backend can retrieve DB schema and backend source
[ ] frontend can retrieve UI docs and frontend source
```

---

### Phase 5 — Retrieval quality improvement

Deliverables:

```text
[ ] Query expansion
[ ] Hybrid keyword + vector search
[ ] Reranker interface
[ ] Deduplication by file path + chunk hash
[ ] Score explanation
[ ] Feedback endpoint
```

Acceptance criteria:

```text
[ ] Search for exact config keys works
[ ] Vietnamese queries retrieve English docs
[ ] English queries retrieve Vietnamese docs
[ ] Duplicate chunks are reduced
```

---

### Phase 6 — Production hardening

Deliverables:

```text
[ ] Structured JSON logs
[ ] Metrics endpoint
[ ] Rate limiting
[ ] Admin reset index endpoint
[ ] Backup/restore notes for Qdrant volume
[ ] Docker healthchecks
[ ] CI tests
```

Acceptance criteria:

```text
[ ] Service restarts safely
[ ] Index lock prevents concurrent duplicate indexing
[ ] API returns safe error messages
[ ] Logs do not include secrets
```

---

## 21. Testing strategy

### 21.1 Unit tests

Test các module:

```text
role_policy.py
source_policy.py
translator.py
secret_scanner.py
chunker.py
context_pack.py
retriever.py
```

### 21.2 Integration tests

```text
[ ] Start Qdrant + Redis
[ ] Index sample workspace
[ ] Search by each role
[ ] Verify forbidden content is blocked
[ ] Verify VI query returns relevant EN context
[ ] Verify EN query returns relevant VI context
```

### 21.3 Sample test cases

#### Case 1: technical-lead

Input:

```json
{
  "role": "technical-lead",
  "query": "Tìm kiến trúc triển khai RAG cho Hermes Agent"
}
```

Expected:

```text
Return architecture docs, deployment docs, API docs.
```

#### Case 2: account-manager

Input:

```json
{
  "role": "account-manager",
  "query": "Tóm tắt tiến độ triển khai hệ thống RAG"
}
```

Expected:

```text
Return roadmap, status, release notes.
Do not return source code or devops config.
```

#### Case 3: devops

Input:

```json
{
  "role": "devops",
  "query": "Kiểm tra cấu hình Docker Compose cho Qdrant và Redis"
}
```

Expected:

```text
Return docker-compose.yml chunks and deployment docs.
```

#### Case 4: designer

Input:

```json
{
  "role": "designer",
  "query": "Tìm user flow cho màn hình quản lý agent"
}
```

Expected:

```text
Return design docs, UI spec, user flow.
Do not return backend internals unless tagged for designer.
```

---

## 22. Context pack format cho agent

Context pack nên dùng định dạng text dễ đọc với nguồn rõ ràng.

```text
<CONTEXT_PACK>
Role: technical-lead
Project: claw3d-hermes
Query Original: Tìm kiến trúc RAG cho Hermes Agent
Query English: Find RAG architecture for Hermes Agent

[CONTEXT 1]
Path: docs/ARCHITECTURE.md
Source Type: architecture
Security Level: internal
Score: 0.86
Chunk: 2
Content:
...

[CONTEXT 2]
Path: docker-compose.yml
Source Type: devops_config
Security Level: internal
Score: 0.78
Chunk: 0
Content:
...

Rules:
- Use only the provided context when answering project-specific questions.
- Cite file paths when making claims about the project.
- Do not expose or infer secrets.
- If context is insufficient, say what information is missing.
</CONTEXT_PACK>
```

---

## 23. Agent behavior guideline

Hermes role prompts/profiles are maintained in `config/shared/agent-profiles.yml`. Each role must use only role-scoped RAG context that is permitted by `config/shared/role-policy.yml`; role prompts must not instruct an agent to read context outside its allowed source types, path prefixes, or security levels.

### 23.1 Common RAG-first rules

For every Hermes role:

1. If a question or project task depends on codebase or docs, call `project_rag_search` before answering or acting.
2. If a task is large, requires planning, or needs multi-step implementation, call `project_rag_context_pack` before producing the plan or implementation.
3. Prioritize retrieved RAG context over model memory for project-specific work.
4. When making a claim about the project, cite source file paths from retrieved context.
5. If context is missing, incomplete, or outside the role scope, state exactly what is missing instead of guessing.
6. Never request, expose, summarize, or reconstruct secrets, credentials, tokens, private keys, or raw secret-bearing files.

### 23.2 technical-lead

Workflow:

```text
1. Call project_rag_search for architecture docs and decision records.
2. Call project_rag_search for roadmap, issues, and related source modules.
3. For broad initiatives or multi-step implementation, call project_rag_context_pack.
4. Cite source paths from RAG context for project claims.
5. Produce an implementation-ready task breakdown by role, dependency, and acceptance check.
```

### 23.3 developer-backend

Workflow:

```text
1. Call project_rag_search for backend source and service modules.
2. Call project_rag_search for API docs or API contract.
3. Call project_rag_search for DB schema and migrations when persistence is involved.
4. For multi-step backend work, call project_rag_context_pack.
5. Cite source paths and state missing backend/API/schema context explicitly.
```

### 23.4 developer-frontend

Workflow:

```text
1. Call project_rag_search for UI docs and frontend source.
2. Call project_rag_search for routes, components, screens, and user-facing flows.
3. Call project_rag_search for API contract before integration work.
4. For multi-screen or multi-step frontend work, call project_rag_context_pack.
5. Cite source paths and state missing UI/API context explicitly.
```

### 23.5 qa-tester

Workflow:

```text
1. Call project_rag_search for requirements and acceptance criteria.
2. Call project_rag_search for bug reports, issues, and existing test cases.
3. For end-to-end or release-level test planning, call project_rag_context_pack.
4. Cite source paths for requirement and quality claims.
5. State missing acceptance criteria or test evidence explicitly.
```

### 23.6 devops

Workflow:

```text
1. Call project_rag_search for deployment and operations docs.
2. Call project_rag_search for Docker, Nginx, infrastructure, and CI/CD config.
3. Call project_rag_search for filtered logs or known operation issues when troubleshooting.
4. For multi-step rollout, incident, or infrastructure changes, call project_rag_context_pack.
5. Cite source paths and never expose real secrets.
```

### 23.7 designer

Workflow:

```text
1. Call project_rag_search for design docs and UI specs.
2. Call project_rag_search for user flows, journeys, and relevant frontend UI references.
3. For multi-screen design work, call project_rag_context_pack.
4. Cite source paths for project-specific design claims.
5. State missing design context explicitly instead of inventing UI requirements.
```

### 23.8 account-manager

Workflow:

```text
1. Call project_rag_search for client brief and requirements.
2. Call project_rag_search for roadmap, release notes, and delivery status.
3. For multi-stakeholder updates or delivery planning, call project_rag_context_pack.
4. Cite source paths for project-status claims.
5. Do not access source code, logs, DB schema, devops config, or internal-only context.
```

---

## 24. Security requirements

### 24.1 Không index secret

Bắt buộc chặn:

```text
.env
private key
API key
OAuth token
database password
Redis password
Cloudflare token
GitHub token
```

### 24.2 Không trả context vượt quyền

Ví dụ:

- `account-manager` không được xem source code.
- `designer` không được xem DB schema hoặc Docker secret.
- `qa-tester` không được xem credential.
- `devops` được xem `.env.example` nhưng không được xem `.env` thật.

### 24.3 Audit log

Mỗi request cần log:

```json
{
  "timestamp": "2026-07-03T00:00:00Z",
  "query_id": "qry_abc",
  "project_id": "claw3d-hermes",
  "role": "technical-lead",
  "query_hash": "sha256...",
  "translated": true,
  "top_k": 8,
  "result_count": 6,
  "duration_ms": 132,
  "status": "ok"
}
```

Không log raw secret hoặc nội dung credential.

---

## 25. Definition of Done

Hệ thống MVP được xem là hoàn thành khi:

```text
[ ] Docker Compose chạy được Qdrant, Redis, RAG API, RAG worker
[ ] Có thể index workspace read-only
[ ] Có thể search bằng tiếng Việt
[ ] Query tiếng Việt được chuyển sang tiếng Anh trước khi embedding
[ ] Qdrant lưu metadata đầy đủ
[ ] Redis cache translation/search
[ ] Role policy hoạt động
[ ] Context pack trả về path, score, source type
[ ] MCP bridge gọi được RAG API
[ ] account-manager không truy xuất được source code
[ ] devops truy xuất được Docker/Nginx/CI docs
[ ] technical-lead truy xuất được architecture/source/roadmap
[ ] Secret scanner chặn `.env`, token, private key
[ ] Có test cơ bản cho role policy, translation, search, indexing
```

---

## 26. Lệnh vận hành MVP

Start services:

```bash
docker compose up -d --build
```

Health check:

```bash
curl http://localhost:9715/v1/health
```

Index workspace:

```bash
curl -X POST http://localhost:9715/v1/index/workspace \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer change-me" \
  -d '{
    "project_id": "claw3d-hermes",
    "workspace_id": "main-workspace",
    "workspace_path": "/workspace",
    "force_recreate": false,
    "translate_vi_to_en": true
  }'
```

Search tiếng Việt:

```bash
curl -X POST http://localhost:9715/v1/rag/search \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer change-me" \
  -d '{
    "project_id": "claw3d-hermes",
    "workspace_id": "main-workspace",
    "role": "technical-lead",
    "query": "Tìm tài liệu triển khai RAG cho Hermes Agent với Qdrant và Redis",
    "query_language": "vi",
    "top_k": 8,
    "translate_query": true
  }'
```

Get context pack:

```bash
curl -X POST http://localhost:9715/v1/rag/context-pack \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer change-me" \
  -d '{
    "project_id": "claw3d-hermes",
    "workspace_id": "main-workspace",
    "role": "developer-backend",
    "task": "Thiết kế API search cho hệ thống RAG",
    "query_language": "vi",
    "top_k": 10,
    "max_context_tokens": 8000
  }'
```

---

## 27. Ghi chú triển khai cho Codex

Codex nên triển khai theo thứ tự:

```text
1. Bootstrap repo và Docker Compose
2. Implement FastAPI health + config loader
3. Implement Redis/Qdrant clients
4. Implement role policy loader
5. Implement translator interface với mock provider trước
6. Implement workspace scanner + secret scanner
7. Implement chunker
8. Implement embedding interface với mock provider trước
9. Implement Qdrant upsert/search
10. Implement context pack builder
11. Implement MCP bridge
12. Add tests
13. Replace mock translator/embedding bằng provider thật
```

Không nên implement ngay quá nhiều provider. MVP nên dùng interface rõ ràng trước:

```python
class TranslatorProvider:
    def translate_vi_to_en(self, text: str) -> str:
        raise NotImplementedError

class EmbeddingProvider:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError
```

Sau đó mới cắm provider thật.

---

## 28. Kết luận

Hệ thống RAG cho Hermes Agent nên được xây dựng như một service độc lập:

```text
Hermes Agent
  → MCP RAG Bridge
  → Hermes RAG API
  → Redis cache/queue
  → Qdrant vector database
  → Workspace/docs/source/design/client knowledge
```

Điểm quan trọng nhất của hệ thống này là:

1. Có role policy rõ ràng.
2. Không index secret.
3. Luôn giữ source path trong kết quả.
4. Hỗ trợ tiếng Việt bằng pipeline VI → EN.
5. Dùng Redis để cache và lock indexing.
6. Dùng Qdrant làm vector storage chính.
7. Context pack phải đủ rõ để agent có thể lập kế hoạch và implement ngay.

