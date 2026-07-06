import pytest

pytestmark = pytest.mark.hermes_brain

from pathlib import Path

from rag_api.schemas import SearchRequest
from rag_api.wiki_recall import recall_compiled_wiki


def test_wiki_recall_reads_compiled_wiki_before_semantic_or_raw(tmp_path, monkeypatch):
    brain = tmp_path / "hermes-brain"
    wiki = brain / "wiki" / "errors"
    wiki.mkdir(parents=True)
    (brain / "index.md").write_text("# Index\n- wiki/errors/9router-request-is-not-defined.md\n", encoding="utf-8")
    (wiki / "9router-request-is-not-defined.md").write_text(
        """---
id: error-9router-request
-type: error
status: active
project: hermes-agent-workflow
confidence: high
last_verified: 2026-07-05
tags: [9router, request]
---
# Error: Request is not defined

Use a Node runtime compatible request adapter for 9Router.
""".replace("-type", "type"),
        encoding="utf-8",
    )
    import rag_api.wiki_recall as wiki_recall

    monkeypatch.setattr(wiki_recall, "WIKI_ROOT", brain)
    monkeypatch.setattr(wiki_recall, "COMPILED_WIKI_DIR", brain / "wiki")
    monkeypatch.setattr(wiki_recall, "INDEX_PATH", brain / "index.md")

    request = SearchRequest(project_id="hermes-agent-workflow", role="devops", query="9Router Request is not defined", top_k=3)
    recall = recall_compiled_wiki(request, {"max_top_k": 3})

    assert recall["workflow"]["source_of_truth"] == "compiled_wiki"
    assert recall["workflow"]["raw_chunks_allowed_for"] == ["verify", "recompile_wiki"]
    assert recall["results"][0]["source_type"] == "compiled_wiki_page"
    assert recall["results"][0]["path"] == "wiki/errors/9router-request-is-not-defined.md"
    assert recall["intent"]["page_type"] == "error"
