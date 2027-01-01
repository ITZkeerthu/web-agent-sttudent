import importlib
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402


@pytest.mark.parametrize("value,expected", [
    ("", False), ("0", False), ("no", False), ("false", False),
    ("1", True), ("true", True), (" TRUE ", True), ("Yes", True),
])
def test_insecure_ssl_flag_parsing(monkeypatch, value, expected):
    monkeypatch.setenv("ALLOW_INSECURE_SSL", value)
    reloaded = importlib.reload(config)
    try:
        assert reloaded.ALLOW_INSECURE_SSL is expected
        # aiohttp: None keeps default verification, False disables it.
        assert reloaded.SSL_VERIFY_ARG is (False if expected else None)
    finally:
        monkeypatch.delenv("ALLOW_INSECURE_SSL", raising=False)
        importlib.reload(config)


def test_tls_verification_on_by_default(monkeypatch):
    monkeypatch.delenv("ALLOW_INSECURE_SSL", raising=False)
    reloaded = importlib.reload(config)
    assert reloaded.SSL_VERIFY_ARG is None


def test_limits_are_consistent():
    limits = config.Limits()
    assert limits.MAX_OUTBOUND_LINKS < limits.HARD_REJECT_OUTBOUND_LINKS
    assert limits.MAX_CONCURRENCY >= 1
    assert limits.MAX_LEARNED_TERMS <= limits.MAX_KEYWORDS


def test_timing_ranges_are_ordered():
    timing = config.Timing()
    assert timing.SEARCH_MIN_INTERVAL <= timing.SEARCH_MAX_INTERVAL
    assert timing.CYCLE_MIN_SLEEP <= timing.CYCLE_MAX_SLEEP


def test_penalties_are_negative_and_bonuses_positive():
    weights = config.ScoringWeights()
    assert weights.SPAM_KEYWORD_PENALTY < 0
    assert weights.EXCESS_OUTBOUND_LINKS_PENALTY < 0
    assert weights.LISTICLE_PATTERN_PENALTY < 0
    assert weights.ENTITY_MATCH > 0 and weights.BENEFIT_MATCH > 0


def test_core_vocabulary_never_contains_spam_terms():
    spam = set(config.SPAM_KEYWORDS)
    for group, terms in config.CORE_VOCABULARY.items():
        assert not spam & set(terms), group
        assert all(t == t.lower() for t in terms), group


def test_synonym_graph_is_lowercase_and_has_no_self_links():
    for key, values in config.SYNONYM_GRAPH.items():
        assert key == key.lower()
        assert key not in values
        assert all(v == v.lower() for v in values)
