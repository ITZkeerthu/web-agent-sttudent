import asyncio
import json
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from health import HealthServer  # noqa: E402
from timeutil import utc_now  # noqa: E402


def _call(handler):
    resp = asyncio.run(handler(None))
    return resp.status, json.loads(resp.text)


def test_health_reports_healthy():
    status, body = _call(HealthServer().health_handler)
    assert status == 200
    assert body["status"] == "healthy"
    assert "uptime" in body and "timestamp" in body


def test_stats_without_engine_is_503():
    status, body = _call(HealthServer().stats_handler)
    assert status == 503
    assert "error" in body


def test_stats_with_full_engine():
    start = utc_now()
    engine = SimpleNamespace(_cycle_count=7, _error_count=2, _start_time=start)
    status, body = _call(HealthServer(engine).stats_handler)
    assert status == 200
    assert body == {
        "cycles_completed": 7,
        "errors_count": 2,
        "start_time": start.isoformat(),
    }


def test_stats_with_engine_missing_counters():
    status, body = _call(HealthServer(SimpleNamespace()).stats_handler)
    assert status == 200
    assert body["cycles_completed"] == 0
    assert body["errors_count"] == 0
    assert body["start_time"]
