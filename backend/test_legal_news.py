from datetime import datetime, timedelta, timezone

from fastapi import BackgroundTasks

from backend.api.legal_news import _canonical_url, _database_text, _needs_refresh, latest_news


def test_non_utf8_database_does_not_break_the_news_refresh():
    assert _database_text("Court’s latest judgment", "cp1252") == "Court’s latest judgment"
    assert _database_text("अदालत का निर्णय", "cp1252") is None
    assert _database_text("Valid title\x00bad", "cp1252") is None
    assert _database_text("अदालत का निर्णय", "utf-8") == "अदालत का निर्णय"


def test_canonical_news_links_are_valid_ascii_urls():
    assert _canonical_url("https://例え.テスト/判決") == "https://xn--r8jz45g.xn--zckzah/%E5%88%A4%E6%B1%BA"


def test_empty_feed_starts_automatic_refresh():
    assert _needs_refresh([], None, datetime.now(timezone.utc))


def test_fresh_articles_do_not_refresh_and_stale_articles_do():
    now = datetime.now(timezone.utc)
    state = type("State", (), {"status": "healthy", "last_started_at": now, "last_error_at": None, "last_success_at": now - timedelta(minutes=5)})()
    assert not _needs_refresh([object()], state, now)
    state.last_success_at -= timedelta(hours=1)
    assert _needs_refresh([object()], state, now)


def test_active_refresh_and_recent_empty_failure_are_throttled():
    now = datetime.now(timezone.utc)
    state = type("State", (), {"status": "refreshing", "last_started_at": now, "last_error_at": None, "last_success_at": None})()
    assert not _needs_refresh([], state, now)


class _Scalars:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class _DB:
    def __init__(self, articles, state):
        self.articles, self.state = articles, state

    async def scalars(self, _query):
        return _Scalars(self.articles)

    async def get(self, _model, _key):
        return self.state


async def test_first_news_request_schedules_automatic_refresh():
    tasks = BackgroundTasks()
    result = await latest_news(tasks, db=_DB([], None))
    assert result["items"] == []
    assert result["status"] == "refreshing"
    assert len(tasks.tasks) == 1


async def test_saved_news_is_returned_while_refresh_is_scheduled():
    now = datetime.now(timezone.utc)
    article = type("Article", (), {"id": "1", "headline": "Court update", "original_url": "https://example.org/news", "image_url": None, "publisher": "example.org", "published_at": None, "retrieved_at": now, "category": "Courts", "original_description": "Provider description", "ai_summary": None, "why_it_matters": None, "source_type": "publisher"})()
    state = type("State", (), {"status": "healthy", "last_started_at": now - timedelta(hours=1), "last_error_at": None, "last_success_at": now - timedelta(hours=1)})()
    tasks = BackgroundTasks()
    result = await latest_news(tasks, db=_DB([article], state))
    assert result["items"][0]["headline"] == "Court update"
    assert result["items"][0]["description"] == "Provider description"
    assert result["status"] == "refreshing"
    assert len(tasks.tasks) == 1
    state.status, state.last_started_at, state.last_error_at = "unavailable", None, now
    assert not _needs_refresh([], state, now)
