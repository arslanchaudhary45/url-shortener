"""Unit tests for shortener core logic."""
import pytest

import shortener as core


@pytest.fixture
def empty_store(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA_FILE", str(tmp_path / "links.json"))
    return tmp_path


def _sample(**overrides):
    data = {'url': 'https://example.com/some/very/long/page', 'code': '', 'title': 'Example page'}
    data.update(overrides)
    return data


def test_add_and_list(empty_store):
    record = core.add_record(_sample())
    assert record["id"] == 1
    records = core.list_records()
    assert len(records) == 1
    assert records[0]["id"] == record["id"]


def test_add_requires_required_fields(empty_store):
    with pytest.raises(core.ShortenerError):
        core.add_record(_sample(url="not-a-url"))


def test_search_finds_matching_text(empty_store):
    core.add_record(_sample())
    needle = str(_sample()["title"])[:4]
    assert len(core.list_records(search=needle)) == 1
    assert core.list_records(search="zzzz-no-match") == []


def test_update_and_delete(empty_store):
    record = core.add_record(_sample())
    updated = core.update_record(record["id"], {"title": "Updated title"})
    assert updated["id"] == record["id"]
    assert core.delete_record(record["id"])["id"] == record["id"]
    assert core.list_records() == []
    with pytest.raises(core.ShortenerError):
        core.get_record(record["id"])


def test_stats_counts(empty_store):
    core.add_record(_sample())
    core.add_record(_sample())
    assert core.stats()["total"] == 2


def test_update_missing_record_raises(empty_store):
    with pytest.raises(core.ShortenerError):
        core.update_record(999, {"title": "Updated title"})



def test_shorten_generates_code(empty_store):
    link = core.shorten("https://example.com/page")
    assert len(link["code"]) == 6
    assert link["clicks"] == 0
    assert core.resolve(link["code"]) == "https://example.com/page"
    assert core.get_record(link["id"])["clicks"] == 1


def test_duplicate_custom_code_raises(empty_store):
    core.shorten("https://example.com/one", code="mypage")
    with pytest.raises(core.ShortenerError):
        core.shorten("https://example.com/two", code="mypage")


def test_resolve_unknown_returns_none(empty_store):
    assert core.resolve("nope123") is None

