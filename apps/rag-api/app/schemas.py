from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


IndexMode = Literal["incremental", "force_project", "force_workspace", "path_subset", "recreate_collection"]


class IndexWorkspaceRequest(BaseModel):
    project_id: str
    workspace_id: str = "main-workspace"
    workspace_path: str = "/workspace"
    mode: IndexMode = "incremental"
    force_recreate: bool = False
    path_prefixes: list[str] = Field(default_factory=list)
    include_patterns: list[str] = Field(default_factory=lambda: ["**/*.md", "**/*.ts", "**/*.py", "**/*.yml"])
    exclude_patterns: list[str] = Field(default_factory=lambda: ["**/node_modules/**", "**/.git/**", "**/.env"])
    translate_vi_to_en: bool = True


class SearchRequest(BaseModel):
    project_id: str
    workspace_id: str = "main-workspace"
    role: str
    query: str = Field(min_length=1)
    query_language: Literal["vi", "en"] = "vi"
    top_k: int = Field(default=8, ge=1, le=100)
    source_types: list[str] = Field(default_factory=list)
    path_prefixes: list[str] = Field(default_factory=list)
    translate_query: bool = True
    include_original_text: bool = True
    include_translated_text: bool = True




class AdminReadyResponse(BaseModel):
    status: str
    roles: list[str]


class AdminIndexLock(BaseModel):
    key: str
    project_id: str | None = None
    owner: str | None = None
    ttl_seconds: int | None = None


class AdminServiceHealth(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str
    error: str | None = None


class AdminIndexJobSummary(BaseModel):
    model_config = ConfigDict(extra="allow")

    key: str | None = None
    job_id: str
    project_id: str | None = None
    workspace_id: str | None = None
    status: str | None = None
    mode: str | None = None
    files_scanned: int = 0
    files_indexed: int = 0
    chunks_indexed: int = 0
    files_skipped_secret: int = 0
    errors_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None
    queued_at: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    duration_ms: int | float | None = None
    ttl_seconds: int | None = None


class AdminIndexJobDetail(AdminIndexJobSummary):
    errors: list[dict[str, Any]] = Field(default_factory=list)


class AdminDashboardResponse(BaseModel):
    collection: str
    queue_length: int | None = None
    locks: list[AdminIndexLock] = Field(default_factory=list)
    recent_jobs: list[AdminIndexJobSummary] = Field(default_factory=list)
    health: dict[str, AdminServiceHealth] = Field(default_factory=dict)
    vector_count: int | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    recent_failed_jobs: list[AdminIndexJobSummary] = Field(default_factory=list)


class AdminQueryInspectRequest(SearchRequest):
    pass


class AdminQueryInspectResponse(BaseModel):
    query_original: str
    detected_language: str
    query_en: str
    translation: dict[str, Any] | None = None
    cache: dict[str, Any]
    role_policy: dict[str, Any]
    qdrant_filters: dict[str, Any]
    raw_candidates: list[dict[str, Any]] = Field(default_factory=list)
    reranked_results: list[dict[str, Any]] = Field(default_factory=list)
    score_explanations: list[dict[str, Any]] = Field(default_factory=list)


class AdminLogEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    action: str | None = None
    level: str = "info"
    source: str = "rag-api"
    message: str | None = None
    destructive: bool = False
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class AdminIntegrationStatus(BaseModel):
    api: dict[str, Any]
    qdrant: dict[str, Any]
    redis: dict[str, Any]
    active_config_paths: dict[str, str | None]
    enabled_features: dict[str, bool]


class AdminManualActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)
    confirm: bool = False


class AdminManualActionResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str
    project_id: str | None = None
    collection: str | None = None
    job_id: str | None = None
    retry_of: str | None = None


class AdminIndexJobsResponse(BaseModel):
    jobs: list[AdminIndexJobSummary]


class ContextPackRequest(BaseModel):
    project_id: str
    workspace_id: str = "main-workspace"
    role: str
    task: str = Field(min_length=1)
    query_language: Literal["vi", "en"] = "vi"
    max_context_tokens: int = Field(default=8000, ge=1, le=50000)
    top_k: int = Field(default=10, ge=1, le=100)
    required_source_types: list[str] = Field(default_factory=list)


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1)
    mode: Literal["query", "document", "task"] = "query"
    preserve_terms: bool = True


class SourceRef(BaseModel):
    path: str
    chunk_index: int = 0
    score: float
    source_type: str | None = None
    security_level: str | None = None
    score_explanation: dict[str, Any] = Field(default_factory=dict)


class SearchResult(SourceRef):
    id: str | None = None
    text: str | None = None
    original_text: str | None = None
    translated_text: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    query_id: str
    project_id: str
    role: str
    query_original: str
    query_en: str
    results: list[SearchResult]
    intent: dict[str, Any] = Field(default_factory=dict)
    workflow: dict[str, Any] = Field(default_factory=dict)


class ContextPackResponse(BaseModel):
    context_pack_id: str
    role: str
    task_original: str
    task_en: str
    context: str
    sources: list[SourceRef]
    policy: dict[str, Any]
    intent: dict[str, Any] = Field(default_factory=dict)
    workflow: dict[str, Any] = Field(default_factory=dict)


class FeedbackRequest(BaseModel):
    query_id: str | None = None
    context_pack_id: str | None = None
    rating: int = Field(ge=1, le=5)
    selected_chunk_ids: list[str] = Field(default_factory=list)
    comment: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def has_target(self) -> "FeedbackRequest":
        if not self.query_id and not self.context_pack_id:
            raise ValueError("query_id or context_pack_id is required")
        return self
