from uuid import uuid4


def build_context_pack(request, results: list[dict], task_en: str, workflow: dict | None = None, intent: dict | None = None) -> dict:
    max_chars = request.max_context_tokens * 4
    sections: list[str] = []
    sources: list[dict] = []
    used_chars = 0

    seen: set[str] = set()
    for result in results:
        metadata = result.get("metadata") or {}
        dedup_key = str((result.get("path", ""), metadata.get("content_hash") or metadata.get("chunk_id") or result.get("chunk_index", 0)))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        text = result.get("translated_text") or result.get("original_text") or result.get("text") or ""
        source_kind = result.get("source_type", "unknown")
        locator = result.get("path", "") if source_kind == "compiled_wiki_page" else f"{result.get('path', '')}#chunk-{result.get('chunk_index', 0)}"
        header = f"[source: {locator} score={result.get('score', 0):.4f} type={source_kind}]"
        block = f"{header}\n{text}".strip()
        if used_chars + len(block) > max_chars:
            break
        sections.append(block)
        used_chars += len(block)
        sources.append({
            "path": result.get("path", ""),
            "chunk_index": int(result.get("chunk_index", 0)),
            "score": float(result.get("score", 0)),
            "source_type": result.get("source_type"),
            "security_level": result.get("security_level"),
            "score_explanation": result.get("score_explanation") or {},
        })

    return {
        "context_pack_id": f"ctx_{uuid4().hex}",
        "role": request.role,
        "task_original": request.task,
        "task_en": task_en,
        "context": "\n\n".join(sections),
        "sources": sources,
        "policy": {"must_cite_sources": True, "source_of_truth": "compiled_wiki", "raw_sources_allowed_for": ["verify", "recompile_wiki"], "forbidden_actions": ["expose_secret", "write_env_file"]},
        "workflow": workflow or {},
        "intent": intent or {},
    }
