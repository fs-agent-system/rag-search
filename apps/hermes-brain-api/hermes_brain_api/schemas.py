from typing import Any, Literal

from pydantic import BaseModel, Field


Confidence = Literal["low", "medium", "high", "unknown"]


class WikiPageSummary(BaseModel):
    page_id: str
    path: str
    title: str
    summary: str = ""
    confidence: Confidence = "unknown"
    last_verified: str | None = None


class WikiPage(WikiPageSummary):
    status: str | None = None
    frontmatter: dict[str, Any] = Field(default_factory=dict)
    body: str


class RecallRequest(BaseModel):
    query: str = Field(min_length=1)
    role: str | None = None
    project: str | None = None
    max_pages: int = Field(default=5, ge=1, le=25)
    verify: bool = False


class RecallResponse(BaseModel):
    answer_context: str
    pages: list[WikiPageSummary]
    warnings: list[str] = Field(default_factory=list)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    max_pages: int = Field(default=10, ge=1, le=50)


class SearchResponse(BaseModel):
    pages: list[WikiPageSummary]
    warnings: list[str] = Field(default_factory=list)


class ProposePatchRequest(BaseModel):
    page_id: str = Field(min_length=1)
    actor_role: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    patch: str = Field(min_length=1)


class ProposePatchResponse(BaseModel):
    proposal_id: int
    status: Literal["pending"] = "pending"
    page_id: str


class SourcesIngestRequest(BaseModel):
    source_path: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    actor_role: str = Field(min_length=1)
    compile_mode: str = Field(default="update_related_pages", description="MVP compile mode. Update modes create patch proposals; append_only/raw_only/none register only the raw source.")
    content: str | None = None


class SourcesIngestResponse(BaseModel):
    source_id: str
    status: Literal["ingested"] = "ingested"
    created_pages: list[str] = Field(default_factory=list, description="Wiki pages actually created by compile; empty when only a patch proposal is created.")
    updated_pages: list[str] = Field(default_factory=list, description="Wiki pages actually updated by compile; empty when only a patch proposal is created.")
    lint_warnings: list[str] = Field(default_factory=list, description="Compile or lint warnings, including MVP raw-only or patch-proposal notices.")


class LintRequest(BaseModel):
    page_id: str | None = None
    write_report: bool | None = Field(default=None, description="Write a JSON lint report to the configured runtime reports directory. Defaults to HERMES_BRAIN_WRITE_LINT_REPORT.")


class LintIssue(BaseModel):
    rule_id: str
    severity: Literal["error", "warning"]
    path: str
    message: str


class LintResponse(BaseModel):
    status: Literal["ok", "warning", "error"]
    summary: dict[str, int] = Field(default_factory=dict)
    issues: list[LintIssue] = Field(default_factory=list)
    report_path: str | None = None
    warnings: list[str] = Field(default_factory=list)


class VerifyClaimRequest(BaseModel):
    claim: str = Field(min_length=1)
    max_pages: int = Field(default=5, ge=1, le=25)


class VerifyClaimResponse(BaseModel):
    verdict: Literal["supported", "needs_review", "insufficient_evidence"]
    pages: list[WikiPageSummary] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
