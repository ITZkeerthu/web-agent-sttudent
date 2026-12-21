import asyncio
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_tools import DeepCrawlTool, KeywordExpansionTool, StatsTool
from config import CORE_VOCABULARY


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_focus_vertical_queries_use_varied_benefits():
    res = run(KeywordExpansionTool().execute(focus_vertical="software"))
    queries = res.data["queries"]
    assert res.success
    entity_queries = [q for q in queries if q.endswith(tuple(CORE_VOCABULARY["benefits"][:2])) and " software " in q]
    benefits_used = {q.split()[-1] for q in entity_queries}
    assert benefits_used == set(CORE_VOCABULARY["benefits"][:2])


def test_focus_vertical_queries_are_capped_and_unique():
    queries = run(KeywordExpansionTool().execute(focus_vertical="music")).data["queries"]
    assert len(queries) == len(set(queries)) <= 15


def test_recent_terms_expand_via_synonyms():
    queries = run(KeywordExpansionTool().execute(recent_terms=["student discount"])).data["queries"]
    assert "academic discount" in queries
    assert "student pricing" in queries


def test_default_expansion_generates_queries():
    res = run(KeywordExpansionTool().execute())
    assert res.success and 0 < res.data["count"] <= 15


class FakeFetcher:
    def __init__(self, html):
        self.html = html

    async def fetch_with_retry(self, url):
        return None if self.html is None else {"html": self.html}


def test_deep_crawl_prioritises_and_filters_links():
    html = """<a href="/student-discount">Offers</a>
    <a href="/about">About</a>
    <a href="http://example.com/insecure-student">x</a>
    <a href="https://other.com/student">elsewhere</a>"""
    tool = DeepCrawlTool()
    tool._fetcher = FakeFetcher(html)
    res = run(tool.execute("https://example.com/"))
    assert res.success
    assert res.data["priority_links"] == ["https://example.com/student-discount"]
    assert res.data["other_links"] == ["https://example.com/about"]


def test_deep_crawl_reports_fetch_failure():
    tool = DeepCrawlTool()
    tool._fetcher = FakeFetcher(None)
    res = run(tool.execute("https://example.com/"))
    assert not res.success and res.error == "Fetch failed"


class FakeQuery:
    def __init__(self, data=None, count=0):
        self._r = SimpleNamespace(data=data or [], count=count)

    def select(self, *a, **k): return self
    def order(self, *a, **k): return self
    def limit(self, *a, **k): return self
    def eq(self, *a, **k): return self
    def execute(self): return self._r


class FakeClient:
    def table(self, name):
        if name == "offers":
            return FakeQuery([{"domain": "a.com", "title": None, "score": 5}])
        return FakeQuery([], 3)


class FakeDB:
    client = FakeClient()

    async def count_processed(self): return 10
    async def count_offers(self): return 1


def test_stats_tool_handles_offer_without_title():
    res = run(StatsTool(FakeDB()).execute())
    assert res.success, res.error
    assert res.data["recent_offers"] == [{"domain": "a.com", "title": "", "score": 5}]
