import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper import CaptchaError, DuckDuckGoScraper, RateLimitError

RESULT_HTML = (
    "<html><body><a class='result__a' href='//duckduckgo.com/l/?uddg=https%3A%2F%2Fa.edu%2Fdeal&rut=x'>A</a>"
    "<p>Some sites were blocked in your region</p></body></html>"
)
CAPTCHA_HTML = "<html><body>Please verify: are you human? captcha</body></html>"


class FakeResponse:
    def __init__(self, status, html):
        self.status = status
        self._html = html

    async def text(self):
        return self._html

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, status, html):
        self.status, self.html, self.calls = status, html, 0

    def post(self, *args, **kwargs):
        self.calls += 1
        return FakeResponse(self.status, self.html)


def make_scraper(status, html):
    s = DuckDuckGoScraper()
    session = FakeSession(status, html)

    async def no_wait():
        return None

    async def get_session():
        return session

    s._rate_limit = no_wait
    s._get_session = get_session
    return s, session


def run(coro):
    return asyncio.run(coro)


def test_results_page_mentioning_blocked_is_not_a_captcha():
    s, _ = make_scraper(200, RESULT_HTML)
    assert run(s.search("student discount")) == ["https://a.edu/deal"]


def test_captcha_page_without_results_raises():
    s, _ = make_scraper(200, CAPTCHA_HTML)
    with pytest.raises(CaptchaError):
        run(s.search("q"))
    assert s._cooldown_until > 0


def test_rate_limit_status_raises():
    s, _ = make_scraper(429, "")
    with pytest.raises(RateLimitError):
        run(s.search("q"))


def test_non_200_returns_empty():
    s, _ = make_scraper(500, "")
    assert run(s.search("q")) == []


def test_search_batch_stops_after_block(monkeypatch):
    async def fast_sleep(_):
        return None

    monkeypatch.setattr("scraper.asyncio.sleep", fast_sleep)
    s, session = make_scraper(429, "")
    assert run(s.search_batch(["a", "b", "c"])) == {}
    assert session.calls == 1
