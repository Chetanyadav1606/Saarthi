"""
Tests for O(1) trailing-slash normalization and route cache (W1-05 / P1.5).
Asserts that /api/v1/health and /api/v1/health/ both return 200 without 307 redirects.
"""

from starlette.testclient import TestClient
from app.main import (
    app,
    _fastapi_app,
    _STATIC_ROUTES_NO_SLASH,
    _STATIC_ROUTES_WITH_SLASH,
    init_route_cache,
)


def test_route_cache_populated():
    """Verify that route caches are initialized with frozensets and tuples."""
    assert isinstance(_STATIC_ROUTES_NO_SLASH, frozenset)
    assert isinstance(_STATIC_ROUTES_WITH_SLASH, frozenset)
    assert "/api/v1/health" in _STATIC_ROUTES_NO_SLASH
    assert len(_STATIC_ROUTES_NO_SLASH) > 50


def test_health_both_slash_variants_return_200():
    """W1-05 requirement: both /api/v1/health and /api/v1/health/ return 200 without 307 redirect."""
    client = TestClient(app)

    # Without trailing slash
    res_no_slash = client.get("/api/v1/health", follow_redirects=False)
    assert res_no_slash.status_code == 200, f"Expected 200, got {res_no_slash.status_code}"

    # With trailing slash
    res_with_slash = client.get("/api/v1/health/", follow_redirects=False)
    assert res_with_slash.status_code == 200, f"Expected 200, got {res_with_slash.status_code}"


def test_root_path_remains_200():
    """Root path / should be unharmed by trailing slash normalization."""
    client = TestClient(app)
    res = client.get("/", follow_redirects=False)
    assert res.status_code == 200


def test_static_route_lookup_is_o1_without_regex_scan():
    """Static routes in _STATIC_ROUTES_NO_SLASH must be resolved without iterating regexes."""
    import app.main as main_mod
    from unittest.mock import MagicMock

    mock_rx = MagicMock()
    mock_rx.fullmatch.return_value = None

    orig_params = main_mod._PARAM_REGEXES_NO_SLASH
    try:
        main_mod._PARAM_REGEXES_NO_SLASH = (mock_rx,)
        client = TestClient(app)
        res = client.get("/api/v1/health/", follow_redirects=False)
        assert res.status_code == 200
        # Frozenset hit must short-circuit and never call any parameterized regex
        mock_rx.fullmatch.assert_not_called()
    finally:
        main_mod._PARAM_REGEXES_NO_SLASH = orig_params


def test_reinit_route_cache_idempotent():
    """Calling init_route_cache again preserves sets and stability."""
    init_route_cache(_fastapi_app)
    assert "/api/v1/health" in _STATIC_ROUTES_NO_SLASH
