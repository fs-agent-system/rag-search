from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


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


class AdminDashboardResponse(BaseModel):
    collection: str
    queue_length: int | None = None
    locks: list[dict[str, Any]] = Field(default_factory=list)
    recent_jobs: list[dict[str, Any]] = Field(default_factory=list)
    health: dict[str, dict[str, Any]] = Field(default_factory=dict)
    vector_count: int | None = None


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


class ContextPackResponse(BaseModel):
    context_pack_id: str
    role: str
    task_original: str
    task_en: str
    context: str
    sources: list[SourceRef]
    policy: dict[str, Any]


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
