"""Tests for AgentLLM JSON extraction and rate limiting (LLM backend is stubbed)."""
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class _FakeChat:
    def __init__(self, *args, **kwargs):
        self.reply = '{"ok": true}'
        self.fail = False

    def invoke(self, messages):
        if self.fail:
            raise RuntimeError("boom")
        return types.SimpleNamespace(content=self.reply)


@pytest.fixture
def llm_module(monkeypatch):
    stub = types.ModuleType("langchain_nvidia_ai_endpoints")
    stub.ChatNVIDIA = _FakeChat
    monkeypatch.setitem(sys.modules, "langchain_nvidia_ai_endpoints", stub)
    monkeypatch.delitem(sys.modules, "llm_client", raising=False)
    import llm_client
    yield llm_client
    sys.modules.pop("llm_client", None)


@pytest.fixture
def llm(llm_module):
    return llm_module.AgentLLM()


def test_parse_plain_json(llm):
    assert llm._try_parse_json('{"a": 1}') == {"a": 1}


def test_parse_fenced_json(llm):
    assert llm._try_parse_json('Sure:\n```json\n{"a": 2}\n```') == {"a": 2}


def test_parse_embedded_object(llm):
    assert llm._try_parse_json('Result: {"a": 3} done') == {"a": 3}


def test_parse_rejects_non_objects(llm):
    assert llm._try_parse_json("5") is None
    assert llm._try_parse_json("[1, 2]") is None
    assert llm._try_parse_json('```json\n[1]\n```') is None


def test_parse_garbage_returns_none(llm):
    assert llm._try_parse_json("no json here") is None


def test_reason_success(llm):
    resp = llm.reason("sys", "user")
    assert resp.success and resp.parsed == {"ok": True}
    assert llm.calls_remaining == 59


def test_reason_failure_is_captured(llm):
    llm.client.fail = True
    resp = llm.reason("sys", "user")
    assert not resp.success and "boom" in resp.error


def test_rate_limit_blocks_then_resets(llm):
    llm._call_count = llm._max_calls_per_hour
    resp = llm.reason("sys", "user")
    assert not resp.success and "Rate limit" in resp.error
    llm._hour_start -= 3601
    assert llm.reason("sys", "user").success
