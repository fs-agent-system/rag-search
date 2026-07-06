import pytest

pytestmark = pytest.mark.legacy_rag

from pathlib import Path

from rag_worker.chunker import chunk_file
from rag_worker.scanner import scan_workspace
from rag_worker.secret_scanner import looks_secret


def test_scanner_skips_env_and_node_modules(tmp_path):
    (tmp_path / ".env").write_text("API_KEY=secret", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "pkg.js").write_text("module.exports = {}", encoding="utf-8")
    (tmp_path / "src.py").write_text("print('ok')", encoding="utf-8")

    scanned = [path.relative_to(tmp_path).as_posix() for path in scan_workspace(tmp_path)]

    assert scanned == ["src.py"]


def test_secret_scanner_detects_required_markers():
    assert looks_secret("API_KEY=abc")
    assert looks_secret("TOKEN=abc")
    assert looks_secret("PASSWORD=abc")
    assert looks_secret("PRIVATE_KEY=abc")
    assert looks_secret("DATABASE_URL=postgres://user:pass@example/db")


def test_markdown_chunks_by_heading(tmp_path):
    path = tmp_path / "README.md"
    text = "# Intro\nhello\n## Install\nrun it\n## Usage\nuse it"

    chunks = chunk_file(path, text)

    assert [chunk.heading for chunk in chunks] == ["Intro", "Install", "Usage"]


def test_source_code_chunks_by_size(tmp_path):
    path = tmp_path / "main.py"
    chunks = chunk_file(path, "a" * 25, max_chars=10, overlap_chars=0)

    assert [len(chunk.text) for chunk in chunks] == [10, 10, 5]


def test_config_chunks_by_blank_line_blocks(tmp_path):
    path = tmp_path / "app.yml"
    chunks = chunk_file(path, "a: 1\n\nb: 2\n\nc: 3", max_chars=12, overlap_chars=0)

    assert [chunk.text for chunk in chunks] == ["a: 1\n\nb: 2", "c: 3"]


def test_process_job_without_force_recreate_does_not_delete_before_upsert(tmp_path, monkeypatch):
    from rag_worker import indexing_job

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    source = workspace / "doc.md"
    source.write_text("# Title\nhello world", encoding="utf-8")
    events = []

    class FakeCollections:
        collections = [type("Collection", (), {"name": indexing_job.COLLECTION})()]

    class FakeQdrant:
        def get_collections(self):
            return FakeCollections()

        def upsert(self, *, collection_name, points):
            events.append(("upsert", collection_name, points))

        def delete(self, *, collection_name, points_selector, wait):
            events.append(("delete", collection_name, points_selector, wait))

    class FakeRedis:
        def __init__(self):
            self.values = {}

        def get(self, key):
            return self.values.get(key)

        def set(self, key, value, ex=None, nx=False):
            if nx and key in self.values:
                return False
            self.values[key] = value
            return True

        def delete(self, key):
            self.values.pop(key, None)

    monkeypatch.setattr(indexing_job, "_load_source_policy", lambda job: object())
    monkeypatch.setattr(
        indexing_job,
        "scan_workspace_with_metadata",
        lambda *args, **kwargs: iter(
            [
                (
                    source,
                    {
                        "path": "doc.md",
                        "source_type": "docs",
                        "security_level": "internal",
                        "role_scopes": ["technical-lead"],
                        "file_ext": ".md",
                        "tags": [],
                    },
                )
            ]
        ),
    )
    monkeypatch.setattr(
        indexing_job,
        "translate_vi_to_en",
        lambda text, redis_client=None: {
            "normalized_text_en": text,
            "language": "en",
            "translation_status": "original",
            "preserved_terms": [],
            "original_text": text,
        },
    )

    report = indexing_job.process_job(
        {
            "job_id": "job-1",
            "project_id": "project-1",
            "workspace_id": "workspace-1",
            "workspace_path": str(workspace),
            "force_recreate": False,
        },
        redis_client=FakeRedis(),
        qdrant_client=FakeQdrant(),
    )

    assert report["status"] == "ok"
    assert events[0][0] == "upsert"
    assert [event[0] for event in events] == ["upsert", "delete"]
