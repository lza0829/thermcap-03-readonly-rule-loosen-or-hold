from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# The database path must be chosen before app.config is imported.
_TEST_DB_DIR = Path(tempfile.mkdtemp(prefix="thermcap-tests-"))
os.environ["THERMCAP_DB"] = str(_TEST_DB_DIR / "thermcap.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.config as config  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_if_empty  # noqa: E402

DB_PATH = Path(config.DB_PATH)
PAPER_DIR = Path(__file__).resolve().parent / "paper"


@pytest.fixture()
def client():
    """Fresh, fully seeded database per test."""
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(DB_PATH) + suffix)
        if p.exists():
            p.unlink()
    seed_if_empty()
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session", autouse=True)
def paper_dir() -> Path:
    """纸面目录：每轮测试从空开始，主夹具与对照夹具分文件。"""
    if PAPER_DIR.exists():
        for p in PAPER_DIR.glob("*.json"):
            p.unlink()
    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    return PAPER_DIR
