import os, sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def raw_dir(tmp_path, monkeypatch):
    """原始输出写到临时目录，不留在仓库里。"""
    monkeypatch.setenv("HZ_RAW_DIR", str(tmp_path / "raw"))
