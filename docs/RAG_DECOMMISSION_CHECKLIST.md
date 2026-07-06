# Legacy RAG Decommission Checklist

Tài liệu này là checklist vận hành để dừng dần legacy RAG và chuyển Hermes sang Hermes Brain. Mỗi mục nên có owner, ngày hoàn tất, bằng chứng kiểm tra, và quyết định rollback/cutover được ghi lại trước khi xoá runtime cũ.

## 0. Migration note: product boundaries

Current primary services live under explicit Hermes Brain namespaces:

- `apps/hermes-brain-api/` — primary FastAPI memory API for wiki recall/search/writeback.
- `apps/admin-cms/` — primary administration UI for Hermes Brain.
- `hermes-brain/` — Git-native compiled wiki source of truth.
- `scripts/wiki-*.sh` — preferred helper scripts for wiki-first workflows.

Compatibility-only legacy services are isolated under `legacy/`:

- `legacy/rag-api/` — legacy `/v1/*` compatibility API; keep only while clients still need old RAG endpoints.
- `legacy/rag-worker/` — legacy Qdrant indexing worker; keep only for compatibility indexing jobs.
- `legacy/scripts/legacy-rag-*.sh` — deprecated shell wrappers for compatibility operations.

Docker Compose profiles follow the same boundary: `hermes-brain-primary` for primary services and `legacy-rag-compat` for Qdrant/Redis/RAG compatibility services.

## 1. Inventory legacy

### 1.1 Dịch vụ và mã nguồn

- [ ] Liệt kê toàn bộ runtime đang phụ thuộc `legacy/rag-api`:
  - endpoint `/v1/health`, `/v1/index/workspace`, `/v1/rag/search`, `/v1/rag/context-pack`;
  - router/logic còn phục vụ translation, wiki-first search, context pack, Redis cache, Qdrant lookup;
  - container, healthcheck, port mapping, secret mount, log sink.
- [ ] Liệt kê toàn bộ runtime đang phụ thuộc `legacy/rag-worker`:
  - queue consumer, workspace scanner, secret scanner, chunker, Qdrant upsert;
  - Dockerfile/image tag, volume mount workspace, concurrency/lock setting;
  - job status và metric keys trong Redis.
- [ ] Đánh dấu code path legacy nào chỉ còn dùng cho compatibility, code path nào vẫn có traffic thật.
- [ ] Ghi rõ owner quyết định xoá từng service và PR/ticket theo dõi.

### 1.2 Scripts RAG

- [ ] Kiểm kê script legacy trong `legacy/scripts/`, tối thiểu:
  - `legacy/scripts/legacy-rag-index-workspace.sh`;
  - `legacy/scripts/legacy-rag-search.sh`;
  - `legacy/scripts/legacy-rag-reset-qdrant.sh`;
  - `scripts/migrate_rag_to_wiki.py`.
- [ ] Với mỗi script, ghi lại:
  - mục đích cũ;
  - môi trường đang chạy;
  - lệnh Hermes Brain thay thế (`wiki-recall`, `wiki-search`, `wiki-ingest-source`, `wiki-lint`, `wiki-verify-claim`);
  - ngày disable khỏi runbook/CI/cron;
  - ngày xoá khỏi repo.

### 1.3 Biến môi trường RAG

- [ ] Kiểm kê biến môi trường legacy còn được đọc trong compose, `.env`, CI/CD, secrets manager, Helm/nomad/systemd:
  - `RAG_API_KEY`;
  - `RAG_ADMIN_TOKEN`;
  - `RAG_PROJECT_ID`;
  - `RAG_ROLE`;
  - `RAG_API_URL`;
  - `REDIS_URL` nếu chỉ phục vụ RAG runtime;
  - `QDRANT_URL`;
  - `QDRANT_COLLECTION` hoặc giá trị mặc định `hermes_rag_chunks`;
  - embedding/translation provider keys chỉ phục vụ legacy RAG.
- [ ] Phân loại từng biến: `remove`, `rename`, `keep for compatibility`, hoặc `move to Hermes Brain`.
- [ ] Xác nhận biến Hermes Brain thay thế đã có trong secrets manager:
  - `HERMES_BRAIN_API_URL`;
  - `HERMES_BRAIN_API_KEY`;
  - `HERMES_BRAIN_ADMIN_TOKEN`;
  - `HERMES_BRAIN_PATH`;
  - `DATABASE_URL`.

### 1.4 Docs RAG

- [ ] Kiểm kê tài liệu legacy cần chỉnh hoặc archive:
  - `docs/API.md` phần Legacy RAG API;
  - `docs/ARCHITECTURE.md` mô tả RAG API/RAG worker/Qdrant;
  - `docs/QDRANT_BACKUP_RESTORE.md`;
  - `docs/HERMES_MULTI_AGENT_RAG_QDRANT_REDIS.md`;
  - `docs/REDIS_RUNTIME_STATE.md` các key `rag:*`;
  - README/runbook/setup nào còn hướng dẫn dùng `project_rag_*` hoặc script `legacy-rag-*`.
- [ ] Chèn cảnh báo deprecation vào docs còn cần giữ trong compatibility window.
- [ ] Sau cutover, archive hoặc xoá docs legacy không còn đúng.

### 1.5 Tests RAG

- [ ] Kiểm kê test legacy:
  - `tests/test_retriever.py`;
  - `tests/test_worker_indexing_components.py`;
  - `tests/test_integration_docker_compose.py`;
  - `tests/test_docker_compose_config.py` phần kiểm tra service legacy;
  - test Redis/Qdrant/translator/context pack còn gắn với RAG API.
- [ ] Quyết định test nào chuyển sang Hermes Brain, test nào giữ để bảo vệ compatibility, test nào xoá sau decommission.
- [ ] Đảm bảo CI có nhóm test riêng: `hermes-brain-primary` và `legacy-rag-compat` trong compatibility window.

### 1.6 Qdrant collection

- [ ] Xác nhận collection legacy đang dùng, mặc định `hermes_rag_chunks`.
- [ ] Ghi lại số vector, payload schema, snapshot ID, backup location, retention policy.
- [ ] Freeze write vào collection sau khi Hermes Brain đạt tiêu chí cutover.
- [ ] Giữ snapshot read-only trong rollback window.
- [ ] Sau khi hết rollback window, xoá collection và volume/storage Qdrant theo change ticket đã duyệt.

## 2. Migration target

### 2.1 Hermes Brain API

- [ ] Hermes Brain API là memory API chính cho Hermes Agent.
- [ ] Tất cả client mới gọi endpoint wiki-first:
  - `POST /wiki/recall`;
  - `POST /wiki/search`;
  - `GET /wiki/page/{page_id}`;
  - `POST /sources/ingest`;
  - `POST /wiki/propose-patch`;
  - `POST /wiki/lint`;
  - `POST /wiki/verify-claim`.
- [ ] Healthcheck, auth headers, admin token, timeout, retry, log correlation đã được cấu hình.

### 2.2 Markdown wiki

- [ ] `hermes-brain/wiki/` là source of truth cho tri thức đã biên soạn.
- [ ] Raw source được giữ trong Hermes Brain source storage để verify lại khi cần.
- [ ] Agents không ghi trực tiếp vào compiled wiki trong workflow thường ngày; dùng patch proposal để review.
- [ ] Wiki lint chạy trước khi cutover và sau mỗi batch migration.

### 2.3 PostgreSQL metadata

- [ ] `DATABASE_URL` đã cấu hình cho Hermes Brain API ở môi trường cần metadata/audit.
- [ ] Schema metadata được migrate/initialize thành công.
- [ ] Page metadata, source metadata, verification events, patch proposals, audit events có thể query được.
- [ ] Dashboard hoặc truy vấn vận hành tối thiểu đã có cho recall quality, lint findings, patch backlog.

### 2.4 MCP `wiki_*` tools

- [ ] MCP bridge trỏ tới `HERMES_BRAIN_API_URL` đúng môi trường.
- [ ] Hermes prompt/profile ưu tiên thứ tự:
  1. `wiki_recall`;
  2. `wiki_context_pack`;
  3. `wiki_read_page`;
  4. `wiki_search`, `wiki_verify_claim`, `wiki_lint`, `wiki_ingest_source`, `wiki_propose_patch` khi cần.
- [ ] Không thêm prompt/profile mới ưu tiên `project_rag_*`.
- [ ] Telemetry phân biệt tool `wiki_*` và alias `project_rag_*`.

### 2.5 Hermes Brain CMS

- [ ] Admin CMS trỏ tới `HERMES_BRAIN_API_URL` đúng môi trường.
- [ ] Admin token được cấp theo least privilege và có quy trình rotation.
- [ ] CMS hỗ trợ tối thiểu: đọc page/source, review patch proposal, chạy lint, xem metadata/audit.
- [ ] Maintainer đã được hướng dẫn quy trình review write-back và xử lý lint finding.

## 3. Compatibility window

### 3.1 Alias MCP `project_rag_*`

- [ ] Giữ alias chỉ cho migration, không dùng cho flow mới:
  - `project_rag_search` -> `wiki_search`;
  - `project_rag_recall` -> `wiki_recall`;
  - `project_rag_context_pack` -> `wiki_context_pack`.
- [ ] Mốc khuyến nghị:
  - **T0**: ngày deploy Hermes Brain primary và bắt đầu đo traffic alias.
  - **T0 + 14 ngày**: chặn cấu hình/prompt mới dùng `project_rag_*`; mở cảnh báo nếu alias còn traffic.
  - **T0 + 30 ngày**: tắt alias ở staging/dev sau khi không còn caller chủ động.
  - **T0 + 45 ngày**: tắt alias ở production nếu 14 ngày liên tiếp không có lỗi do migration.
  - **T0 + 60 ngày**: xoá alias khỏi bridge/docs/test, trừ khi rollback window được gia hạn bằng quyết định có owner.
- [ ] Điền ngày thật trước cutover:
  - T0: `YYYY-MM-DD`.
  - Staging alias off: `YYYY-MM-DD`.
  - Production alias off: `YYYY-MM-DD`.
  - Repo cleanup: `YYYY-MM-DD`.

### 3.2 Legacy HTTP endpoints

- [ ] Giữ endpoint legacy chỉ cho caller cũ:
  - `/v1/health`;
  - `/v1/index/workspace`;
  - `/v1/rag/search`;
  - `/v1/rag/context-pack`.
- [ ] Mốc khuyến nghị:
  - **T0**: endpoints vẫn trả kết quả nhưng log deprecation warning và caller identity.
  - **T0 + 14 ngày**: dừng cấp caller mới; docs đánh dấu deprecated rõ ràng.
  - **T0 + 30 ngày**: endpoints non-prod trả lỗi có hướng dẫn chuyển sang Hermes Brain, trừ `/v1/health` nếu còn dùng bởi healthcheck cũ.
  - **T0 + 45 ngày**: production chuyển sang read-only/compat mode hoặc trả migration error có kiểm soát.
  - **T0 + 60 ngày**: xoá routing/service legacy nếu rollback criteria đã đạt.
- [ ] Nếu business cần giữ lâu hơn, ghi rõ ngày hết hạn mới, owner phê duyệt, và tiêu chí xoá.

## 4. Cutover steps

### 4.1 Compose/runtime

- [ ] Deploy Hermes Brain API, MCP bridge, PostgreSQL, Admin CMS theo môi trường.
- [ ] Đảm bảo volume/path `HERMES_BRAIN_PATH` chứa wiki, sources, patches, lint reports.
- [ ] Chuyển service dependency từ `rag-api`, `rag-worker`, Qdrant sang Hermes Brain API/PostgreSQL khi phù hợp.
- [ ] Giữ `rag-api`, `rag-worker`, Qdrant ở chế độ compatibility cho đến hết window.
- [ ] Sau freeze, scale down worker legacy để tránh upsert mới vào Qdrant.

### 4.2 Env/secrets

- [ ] Thêm/rotate `HERMES_BRAIN_API_KEY` và `HERMES_BRAIN_ADMIN_TOKEN`.
- [ ] Cấu hình `HERMES_BRAIN_API_URL`, `HERMES_BRAIN_PATH`, `DATABASE_URL`.
- [ ] Xoá biến RAG khỏi app mới; biến legacy chỉ tồn tại trong service compatibility.
- [ ] Kiểm tra không có secret RAG cũ trong docs, sample env, CI logs.

### 4.3 Admin CMS

- [ ] Xác minh CMS đọc được wiki pages và metadata.
- [ ] Xác minh maintainer có thể review/approve/reject patch proposal.
- [ ] Xác minh lint findings hiển thị và có runbook xử lý.
- [ ] Xác minh audit trail ghi actor, action, timestamp, page/source liên quan.

### 4.4 MCP config

- [ ] Cập nhật config Hermes MCP sang server Hermes Brain.
- [ ] Smoke test `wiki_recall`, `wiki_context_pack`, `wiki_read_page`.
- [ ] Smoke test admin tool `wiki_ingest_source`, `wiki_propose_patch`, `wiki_lint` bằng token phù hợp.
- [ ] Đo traffic alias `project_rag_*`; tạo alert nếu còn caller sau deadline.

### 4.5 Docs

- [ ] Cập nhật README/setup/runbook/API để hướng dẫn Hermes Brain là đường chính.
- [ ] Gắn deprecation banner cho legacy RAG API và scripts trong compatibility window.
- [ ] Cập nhật troubleshooting: auth, PostgreSQL metadata, CMS review, wiki lint, recall quality.
- [ ] Lưu lại quyết định cutover, ngày T0, rollback window, owner trực.

### 4.6 Tests

- [ ] Chạy unit/integration tests cho Hermes Brain API.
- [ ] Chạy tests MCP bridge cho `wiki_*` tools và alias compatibility.
- [ ] Chạy tests CMS nếu thay đổi UI/admin workflow.
- [ ] Chạy smoke tests against environment thật trước khi chuyển traffic.
- [ ] Sau cutover, chuyển CI required checks từ RAG-first sang Hermes Brain-first.

### 4.7 Monitoring

- [ ] Dashboard tối thiểu gồm:
  - Hermes Brain API availability/latency/error rate;
  - recall result count và no-result rate;
  - wiki lint finding count;
  - patch proposal backlog/age;
  - PostgreSQL connection/migration status;
  - MCP tool usage split `wiki_*` vs `project_rag_*`;
  - legacy RAG endpoint traffic trong compatibility window.
- [ ] Alert khi:
  - `wiki_recall` no-result/error tăng bất thường;
  - CMS không ghi/read patch proposal được;
  - PostgreSQL metadata sync lỗi;
  - caller vẫn dùng `project_rag_*` sau deadline;
  - legacy endpoints còn production traffic sau deadline.

## 5. Rollback plan

Rollback chỉ dùng khi Hermes Brain recall quality hoặc CMS workflow chưa đủ dùng để vận hành an toàn. Rollback phải giữ dữ liệu mới phát sinh trong Hermes Brain để forward-migrate lại sau khi sửa lỗi.

### 5.1 Điều kiện kích hoạt rollback

- [ ] `wiki_recall` trả kết quả thiếu/không đúng cho bộ canary query quan trọng.
- [ ] `wiki_context_pack` không đủ context để agent hoàn thành workflow chính.
- [ ] CMS không review/merge patch proposal được hoặc audit trail không đáng tin cậy.
- [ ] PostgreSQL metadata lỗi gây mất visibility vận hành quan trọng.
- [ ] Error/latency/no-result rate vượt ngưỡng SLO đã định trong thời gian quan sát.

### 5.2 Hành động rollback

- [ ] Chuyển Hermes MCP config tạm thời về alias/legacy caller đã biết hoạt động.
- [ ] Re-enable hoặc scale up `rag-api` và `rag-worker` nếu đã scale down.
- [ ] Bỏ freeze Qdrant chỉ khi cần index lại, và ghi rõ lý do để tránh drift không kiểm soát.
- [ ] Restore Qdrant từ snapshot nếu collection bị thay đổi sau freeze.
- [ ] Giữ Hermes Brain API/CMS ở chế độ read-only hoặc limited write để không mất patch/source mới.
- [ ] Export patch proposals, sources, metadata phát sinh trong thời gian cutover để re-ingest sau khi fix.

### 5.3 Giới hạn rollback và forward fix

- [ ] Rollback window mặc định tối đa 14 ngày kể từ T0, trừ khi owner gia hạn bằng quyết định ghi nhận.
- [ ] Trong rollback, mọi issue phải có ticket: recall gap, missing wiki page, bad metadata, CMS blocker, MCP config bug.
- [ ] Fix ưu tiên:
  1. bổ sung/biên soạn Markdown wiki;
  2. sửa ranking/recall/context-pack;
  3. sửa CMS review/audit;
  4. bổ sung tests canary;
  5. chạy lại cutover checklist.
- [ ] Không xoá Qdrant collection, legacy endpoints, hoặc `project_rag_*` aliases cho đến khi rollback window đóng và canary pass liên tiếp theo SLO.
