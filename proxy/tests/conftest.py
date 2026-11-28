"""Shared fixtures.

Every test app builds a motion store from the environment. Point it at a throwaway
directory so no test ever writes proxy/data/ or reads a developer's real settings.
"""
import pytest


@pytest.fixture(autouse=True)
def _isolated_motion_env(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTION_DB_PATH", str(tmp_path / "motion.sqlite3"))
    monkeypatch.setenv("MOTION_DIR", str(tmp_path / "motion"))
    monkeypatch.setenv("MOTION_WORK_DIR", str(tmp_path / "motion-work"))
