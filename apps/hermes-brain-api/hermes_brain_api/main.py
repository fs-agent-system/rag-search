from contextlib import asynccontextmanager
import re
import unicodedata

from fastapi import Depends, FastAPI, HTTPException

from .auth import require_admin_auth, require_api_key
from .config import settings
from .metadata_store import hash_text, init_schema, record_verification
from .schemas import *
from .wiki_lint import lint_wiki
from .wiki_store import compile_raw_source, create_patch_proposal, get_page, list_compiled_pages, save_raw_source, score_pages, summarize, sync_page_metadata


def _normalize_verification_text(value: str | None) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value.lower())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9_-]+", " ", without_marks).strip()


def _verification_tokens(value: str | None) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9_-]+", _normalize_verification_text(value)) if len(token) > 1}


def _best_evidence_excerpt(claim: str, page: WikiPage) -> tuple[str | None, float, bool]:
    claim_phrase = _normalize_verification_text(claim)
    claim_tokens = _verification_tokens(claim)
    candidates = [page.title, page.summary, *[line.strip() for line in page.body.splitlines() if line.strip()]]
    best_excerpt: str | None = None
    best_score = 0.0
    exact_match = False
    for candidate in candidates:
        normalized_candidate = _normalize_verification_text(candidate)
        if not normalized_candidate:
            continue
        candidate_tokens = _verification_tokens(candidate)
        token_score = len(claim_tokens & candidate_tokens) / len(claim_tokens) if claim_tokens else 0.0
        phrase_match = bool(claim_phrase and claim_phrase in normalized_candidate)
        score = 1.0 if phrase_match else token_score
        if score > best_score:
            best_excerpt = candidate[:500]
            best_score = score
            exact_match = phrase_match
    return best_excerpt, best_score, exact_match


def _source_ref_from_frontmatter(page: WikiPage) -> str | None:
    source_ref = page.frontmatter.get("source_ref") or page.frontmatter.get("source")
    if source_ref:
        return str(source_ref)
    refs = page.frontmatter.get("source_refs")
    if isinstance(refs, str) and refs and refs != "[]":
        return refs
    return None


def _sync_metadata_on_startup() -> None:
    if settings.init_db_on_startup:
        init_schema()
        for page in list_compiled_pages():
            sync_page_metadata(page)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_runtime_secrets()
    _sync_metadata_on_startup()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Hermes Brain API", version=settings.app_version, lifespan=lifespan)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": settings.app_name, "version": settings.app_version, "port": settings.port}

    @app.post("/wiki/recall", response_model=RecallResponse, dependencies=[Depends(require_api_key)])
    def recall(request: RecallRequest) -> RecallResponse:
        pages = score_pages(request.query, request.max_pages, role=request.role, project=request.project)
        warnings = ["compiled wiki pages were read first; vector/verification fallback is disabled in this MVP"]
        if request.verify:
            warnings.append("verification fallback requested but not configured; returning compiled wiki context")
        context = "\n\n".join(f"# {page.title}\nSource: {page.path}\nConfidence: {page.confidence}\n\n{page.body}" for page in pages)
        return RecallResponse(answer_context=context, pages=[summarize(page) for page in pages], warnings=warnings)

    @app.get("/wiki/page/{page_id}", response_model=WikiPage, dependencies=[Depends(require_api_key)])
    def wiki_page(page_id: str) -> WikiPage:
        page = get_page(page_id)
        if page is None:
            raise HTTPException(status_code=404, detail="wiki page not found")
        return page

    @app.post("/wiki/search", response_model=SearchResponse, dependencies=[Depends(require_api_key)])
    def wiki_search(request: SearchRequest) -> SearchResponse:
        return SearchResponse(pages=[summarize(page) for page in score_pages(request.query, request.max_pages)])

    @app.post("/wiki/propose-patch", response_model=ProposePatchResponse, dependencies=[Depends(require_admin_auth)])
    def propose_patch(request: ProposePatchRequest) -> ProposePatchResponse:
        proposal_id = create_patch_proposal(request.page_id, request.actor_role, request.reason, request.patch)
        return ProposePatchResponse(proposal_id=proposal_id, page_id=request.page_id)

    @app.post(
        "/sources/ingest",
        response_model=SourcesIngestResponse,
        dependencies=[Depends(require_admin_auth)],
        description=(
            "Register a raw source and run the MVP compile service. "
            "Compile modes that request wiki updates create pending patch proposals instead of overwriting wiki pages; "
            "raw-only modes only register the raw source."
        ),
    )
    def sources_ingest(request: SourcesIngestRequest) -> SourcesIngestResponse:
        try:
            raw_record = save_raw_source(request.source_path, request.source_type, request.actor_role, request.compile_mode, request.content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        compile_result = compile_raw_source(raw_record)
        return SourcesIngestResponse(
            source_id=raw_record.source_id,
            created_pages=compile_result.created_pages,
            updated_pages=compile_result.updated_pages,
            lint_warnings=compile_result.lint_warnings,
        )

    @app.post("/wiki/lint", response_model=LintResponse, dependencies=[Depends(require_admin_auth)])
    def wiki_lint(request: LintRequest) -> LintResponse:
        report = lint_wiki(request.page_id)
        warnings = []
        if request.page_id and report["summary"]["files_checked"] == 0:
            warnings.append(f"page not found: {request.page_id}")
        report_path = sorted((settings.hermes_brain_path / "lint" / "reports").glob("wiki-lint-*.json"))[-1]
        return LintResponse(status=report["status"], summary=report["summary"], issues=report["issues"], report_path=report_path.relative_to(settings.hermes_brain_path).as_posix(), warnings=warnings)

    @app.post("/wiki/verify-claim", response_model=VerifyClaimResponse, dependencies=[Depends(require_api_key)])
    def verify_claim(request: VerifyClaimRequest) -> VerifyClaimResponse:
        pages = score_pages(request.claim, request.max_pages)
        top_page = pages[0] if pages else None
        evidence_excerpt, evidence_score, exact_match = _best_evidence_excerpt(request.claim, top_page) if top_page else (None, 0.0, False)
        strong_match = evidence_score >= 0.65

        if not top_page:
            verdict = "insufficient_evidence"
        elif top_page.confidence == "high" and evidence_excerpt and (exact_match or strong_match):
            verdict = "supported"
        else:
            verdict = "needs_review"

        evidence_path = None
        evidence_hash = hash_text(evidence_excerpt) if evidence_excerpt else None
        if top_page:
            evidence_path = _source_ref_from_frontmatter(top_page) or top_page.path
        record_verification(
            "system",
            request.claim,
            verdict,
            top_page.confidence if top_page else "unknown",
            top_page.page_id if top_page else None,
            evidence_path=evidence_path,
            evidence_hash=evidence_hash,
        )
        warnings = ["compiled wiki evidence checked before verification fallback"]
        if top_page and top_page.confidence != "high":
            warnings.append("top compiled wiki evidence is not high confidence")
        if top_page and not (exact_match or strong_match):
            warnings.append("compiled wiki fallback found no exact or strong evidence match; returning needs_review")
        return VerifyClaimResponse(verdict=verdict, pages=[summarize(page) for page in pages], warnings=warnings)

    return app


app = create_app()
