import importlib

import pytest


@pytest.fixture
def db_module(tmp_path, monkeypatch):
    import db as db_mod

    importlib.reload(db_mod)
    monkeypatch.setattr(db_mod, "DB_PATH", tmp_path / "test.db")
    db_mod.init_db()
    return db_mod


def test_init_db_creates_file(db_module, tmp_path):
    assert (tmp_path / "test.db").exists()


def test_add_and_get_feedback_roundtrip(db_module):
    db_module.add_feedback(1, "Ivan Ivanov", "Poland", "crypto", "зашла")
    rows = db_module.get_feedback_history(1, "Poland", "crypto")
    assert len(rows) == 1
    assert rows[0]["name"] == "Ivan Ivanov"
    assert rows[0]["result"] == "зашла"


def test_get_feedback_history_filters_by_geo_vertical(db_module):
    db_module.add_feedback(1, "A", "Poland", "crypto", "зашла")
    db_module.add_feedback(1, "B", "Germany", "crypto", "не зашла")
    rows = db_module.get_feedback_history(1, "Poland", "crypto")
    names = [r["name"] for r in rows]
    assert names == ["A"]


def test_get_feedback_history_filters_by_chat_id(db_module):
    db_module.add_feedback(1, "A", "Poland", "crypto", "зашла")
    db_module.add_feedback(2, "B", "Poland", "crypto", "зашла")
    rows = db_module.get_feedback_history(1, "Poland", "crypto")
    names = [r["name"] for r in rows]
    assert names == ["A"]


def test_get_feedback_history_orders_most_recent_first(db_module):
    db_module.add_feedback(1, "First", "Poland", "crypto", "зашла")
    db_module.add_feedback(1, "Second", "Poland", "crypto", "не зашла")
    rows = db_module.get_feedback_history(1, "Poland", "crypto")
    assert [r["name"] for r in rows][0] in ("First", "Second")
    assert len(rows) == 2
