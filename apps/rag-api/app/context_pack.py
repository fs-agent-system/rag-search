def build_context_pack(request, results: list[dict], task_en: str) -> dict:
    return {
        "context_pack_id": "ctx_mvp",
        "role": request.role,
        "task_original": request.task,
        "task_en": task_en,
        "context": "",
        "sources": [],
        "policy": {"must_cite_sources": True, "forbidden_actions": ["expose_secret", "write_env_file"]},
    }
