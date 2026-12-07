"""Verificação do cutover: runtime sem Chroma e startup sem db_docs."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_runtime_has_no_chroma_dependency():
    for source in (ROOT / "app").rglob("*.py"):
        assert "chroma" not in source.read_text().lower(), source

    requirements = (ROOT / "requirements.txt").read_text().lower()
    assert "chromadb" not in requirements
    assert "langchain-chroma" not in requirements


def test_app_starts_without_db_docs(tmp_path):
    env = os.environ.copy()
    env["API_TOKEN"] = "test-token"
    env["DATABASE_URL"] = "postgresql+psycopg://test@127.0.0.1:55432/fastapi_chat_test"
    env["PYTHONPATH"] = str(ROOT)

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from apiERP import app; print(app.title)",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "Multi-context" in result.stdout
