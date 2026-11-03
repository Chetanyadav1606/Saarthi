"""
Tests for P0-13 / P0.2 / P0.3:
Performance probe harness (backend/scripts/perf_probe.py) and
SQL query counter (app/database.py, app/middleware/logging.py, app/config.py).
"""

import json
import logging
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.database import (
    get_query_count,
    reset_query_counter,
)
from app.main import _fastapi_app
from scripts.perf_probe import (
    ROLE_CREDENTIALS,
    SUITE_DEFINITIONS,
    EndpointSpec,
    PerfProbe,
    ProbeMetric,
    percentile,
)


@pytest.fixture
def client():
    return TestClient(_fastapi_app)


# ─── 1. Percentile calculations ──────────────────────────────────────────────

def test_percentile_empty():
    assert percentile([], 50) == 0.0


def test_percentile_single():
    assert percentile([42.5], 50) == 42.5
    assert percentile([42.5], 95) == 42.5


def test_percentile_known_distributions():
    data = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert percentile(data, 50) == 30.0
    assert percentile(data, 0) == 10.0
    assert percentile(data, 100) == 50.0
    # 95th percentile of 5 items
    p95 = percentile(data, 95)
    assert 40.0 < p95 <= 50.0


# ─── 2. Settings Configuration ───────────────────────────────────────────────

def test_sql_query_count_setting_default():
    s = Settings()
    # By default, SQL_QUERY_COUNT is disabled
    assert s.SQL_QUERY_COUNT is False


def test_sql_query_count_setting_enabled(monkeypatch):
    monkeypatch.setenv("SQL_QUERY_COUNT", "1")
    s = Settings()
    assert s.SQL_QUERY_COUNT is True


# ─── 3. Database Query Counter ───────────────────────────────────────────────

def test_reset_and_get_query_counter():
    reset_query_counter()
    assert get_query_count() == 0


def test_query_counter_increments_when_enabled(monkeypatch):
    from app.database import _before_cursor_execute
    settings = get_settings()
    monkeypatch.setattr(settings, "SQL_QUERY_COUNT", True)

    reset_query_counter()
    initial = get_query_count()

    _before_cursor_execute(None, None, "SELECT 1", None, None, False)
    _before_cursor_execute(None, None, "SELECT 2", None, None, False)

    final = get_query_count()
    assert final == initial + 2


def test_query_counter_does_not_increment_when_disabled(monkeypatch):
    from app.database import _before_cursor_execute
    settings = get_settings()
    monkeypatch.setattr(settings, "SQL_QUERY_COUNT", False)

    reset_query_counter()
    _before_cursor_execute(None, None, "SELECT 1", None, None, False)

    assert get_query_count() == 0


# ─── 4. RequestLoggingMiddleware ─────────────────────────────────────────────

def test_logging_middleware_attaches_header_when_enabled(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "SQL_QUERY_COUNT", True)

    # Health check executes SELECT 1 against PostgreSQL
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert "X-SQL-Queries" in resp.headers
    # Must be a non-negative integer string
    query_count = int(resp.headers["X-SQL-Queries"])
    assert query_count >= 1


def test_logging_middleware_no_header_when_disabled(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "SQL_QUERY_COUNT", False)

    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert "X-SQL-Queries" not in resp.headers


def test_logging_middleware_logs_query_count(client, monkeypatch, caplog):
    settings = get_settings()
    monkeypatch.setattr(settings, "SQL_QUERY_COUNT", True)

    with caplog.at_level(logging.INFO, logger="saarthi.access"):
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200

    log_records = [r.message for r in caplog.records if "saarthi.access" == r.name]
    assert any("queries=" in msg for msg in log_records)


# ─── 5. PerfProbe Suites & Harness ───────────────────────────────────────────

def test_suite_definitions_presence():
    expected_suites = {"dashboard", "lists", "chat", "docs", "health"}
    assert expected_suites.issubset(set(SUITE_DEFINITIONS.keys()))

    for suite_name, specs in SUITE_DEFINITIONS.items():
        assert len(specs) > 0, f"Suite {suite_name} has no endpoints"
        for spec in specs:
            assert isinstance(spec, EndpointSpec)
            assert spec.method in {"GET", "POST", "PUT", "DELETE"}
            assert spec.path.startswith("/api/v1/")
            assert spec.role in set(ROLE_CREDENTIALS) | {"none"}


def test_perf_probe_format_markdown():
    probe = PerfProbe(iterations=3, warmup=1)
    metrics = [
        ProbeMetric(
            suite="dashboard",
            method="GET",
            path="/api/v1/admin/dashboard",
            status_code=200,
            iterations=3,
            min_ms=10.5,
            p50_ms=12.0,
            p95_ms=15.0,
            max_ms=16.2,
            mean_ms=12.9,
            sql_queries="3",
            errors=0,
        )
    ]
    md = probe.format_markdown(metrics, "dashboard")
    assert "# Saarthi Performance Probe Results" in md
    assert "| dashboard | GET | `/api/v1/admin/dashboard` | 200 | 3 |" in md
    assert "10.50 | 12.00 | 15.00 | 16.20 | 12.90 | 3 | 0 |" in md


def test_perf_probe_format_json():
    probe = PerfProbe(iterations=2, warmup=0)
    metrics = [
        ProbeMetric(
            suite="health",
            method="GET",
            path="/api/v1/health",
            status_code=200,
            iterations=2,
            min_ms=5.0,
            p50_ms=5.5,
            p95_ms=6.0,
            max_ms=6.0,
            mean_ms=5.5,
            sql_queries="1",
            errors=0,
            raw_latencies=[5.0, 6.0],
        )
    ]
    raw_json = probe.format_json(metrics, "health")
    data = json.loads(raw_json)
    assert data["suite"] == "health"
    assert len(data["metrics"]) == 1
    assert data["metrics"][0]["p50_ms"] == 5.5
    assert data["metrics"][0]["sql_queries"] == "1"


def test_perf_probe_format_csv():
    probe = PerfProbe()
    metrics = [
        ProbeMetric(
            suite="lists",
            method="GET",
            path="/api/v1/documents",
            status_code=200,
            iterations=1,
            min_ms=8.0,
            p50_ms=8.0,
            p95_ms=8.0,
            max_ms=8.0,
            mean_ms=8.0,
            sql_queries="2",
            errors=0,
        )
    ]
    csv_out = probe.format_csv(metrics)
    assert "Suite,Method,Endpoint,Status" in csv_out
    assert "lists,GET,/api/v1/documents,200" in csv_out


def test_perf_probe_in_process_execution():
    with PerfProbe(in_process=True, iterations=2, warmup=0) as probe:
        # Mock probe_single to verify run_endpoint / run_suite orchestration
        fake_spec = EndpointSpec(
            suite="test",
            method="GET",
            path="/api/v1/test",
            role="none",
        )
        with patch.object(probe, "probe_single", return_value=(15.2, 200, 3)):
            metric = probe.run_endpoint(fake_spec)
            assert metric.status_code == 200
            assert metric.iterations == 2
            assert metric.p50_ms == 15.2
            assert metric.sql_queries == "3"
            assert metric.errors == 0


def test_perf_probe_login_failure_handled_gracefully():
    with PerfProbe(in_process=True) as probe:
        # Mocking client post returning 401
        probe.client.post = MagicMock(return_value=MagicMock(status_code=401))
        success = probe.login("admin")
        assert success is False
        assert probe.tokens["admin"] is None


# ─── P0-14: probed paths are real routes; login sends JSON ───────────────────

def _route_exists(method: str, path: str) -> bool:
    from starlette.routing import Match

    scope = {"type": "http", "method": method, "path": path.split("?", 1)[0], "root_path": ""}
    return any(route.matches(scope)[0] == Match.FULL for route in _fastapi_app.routes)


def test_every_suite_path_resolves_to_a_route():
    missing = [
        f"{spec.method} {spec.path}"
        for specs in SUITE_DEFINITIONS.values()
        for spec in specs
        if not _route_exists(spec.method, spec.path)
    ]
    assert missing == []


def test_plan_query_budget_endpoints_are_probed():
    paths = {spec.path.split("?", 1)[0] for specs in SUITE_DEFINITIONS.values() for spec in specs}
    for required in (
        "/api/v1/admin/dashboard",
        "/api/v1/admin/applications",
        "/api/v1/admin/all-documents",
        "/api/v1/mentor/stats",
        "/api/v1/messages/conversations",
    ):
        assert required in paths


def test_all_suite_pauses_between_suites_only():
    probe = PerfProbe(iterations=1, warmup=0)
    fake = ProbeMetric("s", "GET", "/p", 200, 1, 1, 1, 1, 1, 1)
    with patch.object(probe, "run_endpoint", return_value=fake), \
            patch("scripts.perf_probe.time.sleep") as sleep:
        results = probe.run_suite("all", suite_pause=61)
        assert len(results) == sum(len(v) for v in SUITE_DEFINITIONS.values())
        assert [c.args for c in sleep.call_args_list] == [(61,)] * (len(SUITE_DEFINITIONS) - 1)

        sleep.reset_mock()
        probe.run_suite("dashboard", suite_pause=61)
        sleep.assert_not_called()
    probe.close()


def test_login_posts_json_credentials_for_each_role():
    with PerfProbe(in_process=True, credentials={"mentor": ("m@saarthi.dev", "Mentor@123")}) as probe:
        response = MagicMock(status_code=200)
        response.json.return_value = {"access_token": "tok"}
        probe.client.post = MagicMock(return_value=response)

        assert probe.login("mentor") is True
        _, kwargs = probe.client.post.call_args
        assert kwargs["json"] == {"email": "m@saarthi.dev", "password": "Mentor@123"}
        assert "data" not in kwargs
        assert probe.tokens["mentor"] == "tok"
        assert probe.login("unknown-role") is False
