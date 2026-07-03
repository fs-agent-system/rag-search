from pydantic import BaseModel, Field


class IndexWorkspaceRequest(BaseModel):
    project_id: str
    workspace_id: str = "main-workspace"
    workspace_path: str = "/workspace"
    force_recreate: bool = False
    include_patterns: list[str] = Field(default_factory=lambda: ["**/*.md", "**/*.ts", "**/*.py", "**/*.yml"])
    exclude_patterns: list[str] = Field(default_factory=lambda: ["**/node_modules/**", "**/.git/**", "**/.env"])
    translate_vi_to_en: bool = True


class SearchRequest(BaseModel):
    project_id: str
    workspace_id: str = "main-workspace"
    role: str
    query: str
    query_language: str = "vi"
    top_k: int = 8
    source_types: list[str] = Field(default_factory=list)
    path_prefixes: list[str] = Field(default_factory=list)
    translate_query: bool = True
    include_original_text: bool = True
    include_translated_text: bool = True


class ContextPackRequest(BaseModel):
    project_id: str
    workspace_id: str = "main-workspace"
    role: str
    task: str
    query_language: str = "vi"
    max_context_tokens: int = 8000
    top_k: int = 10
    required_source_types: list[str] = Field(default_factory=list)


class TranslateRequest(BaseModel):
    text: str
    mode: str = "query"
    preserve_terms: bool = True
