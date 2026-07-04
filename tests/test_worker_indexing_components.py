from pathlib import Path

from worker.chunker import chunk_file
from worker.scanner import scan_workspace
from worker.secret_scanner import looks_secret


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
