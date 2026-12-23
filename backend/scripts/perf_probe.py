#!/usr/bin/env python3
"""
Saarthi Performance Probe Harness (P0-13 / P0.2).

Times iterations across endpoint suites, captures response latencies (min/p50/p95/max/mean),
tracks SQL query counts (via X-SQL-Queries when SQL_QUERY_COUNT is enabled),
and outputs results as formatted Markdown, JSON, or CSV.

Usage:
    # Run against a running local uvicorn instance
    python scripts/perf_probe.py --suite all --iterations 5

    # Run in-process without network overhead / external server
    python scripts/perf_probe.py --in-process --suite dashboard

    # Run specific suite with JSON output
    python scripts/perf_probe.py --suite chat --format json --output results.json
"""

import argparse
import csv
import io
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

# Ensure backend root is on sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import httpx  # noqa: E402


def percentile(data: list[float], p: float) -> float:
    """Calculate the p-th percentile of a list of floats (0 to 100)."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    if len(sorted_data) == 1 or p <= 0:
        return round(sorted_data[0], 2)
    if p >= 100:
        return round(sorted_data[-1], 2)
    k = (len(sorted_data) - 1) * (p / 100.0)
    f = int(k)
    c = f + 1
    d0 = sorted_data[f] * (c - k)
    d1 = sorted_data[c] * (k - f)
    return round(d0 + d1, 2)


@dataclass
class EndpointSpec:
    suite: str
    method: str
    path: str
    role: str = "none"  # a key of ROLE_CREDENTIALS, or "none"
    payload: Optional[dict[str, Any]] = None
    description: str = ""


@dataclass
class ProbeMetric:
    suite: str
    method: str
    path: str
    status_code: int
    iterations: int
    min_ms: float
    p50_ms: float
    p95_ms: float
    max_ms: float
    mean_ms: float
    sql_queries: Optional[str] = None  # e.g. "16" or "12-16"
    errors: int = 0
    raw_latencies: list[float] = field(default_factory=list)


# Defaults match app.seed (admin/student) and app.dev_seed (staff personas).
ROLE_CREDENTIALS: dict[str, tuple[str, str]] = {
    "admin": ("admin@saarthi.dev", "Admin@123"),
    "student": ("student@saarthi.dev", "Student@123"),
    "mentor": ("mentor@saarthi.dev", "Mentor@123"),
    "coordinator": ("coordinator@saarthi.dev", "Coord@123"),
    "sysadmin": ("sysadmin@saarthi.dev", "Sysadmin@123"),
}

SUITE_DEFINITIONS: dict[str, list[EndpointSpec]] = {
    "dashboard": [
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/admin/dashboard",
            role="admin",
            description="Admin dashboard overview metrics",
        ),
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/admin/analytics",
            role="admin",
            description="Admin analytics aggregated metrics",
        ),
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/mentor/stats",
            role="mentor",
            description="Mentor summary statistics (PLAN 8.4 budget)",
        ),
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/coordinator/dashboard",
            role="coordinator",
            description="Coordinator dashboard (A-29)",
        ),
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/sysadmin/dashboard",
            role="sysadmin",
            description="System admin dashboard",
        ),
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/tasks/my-tasks",
            role="student",
            description="Student personalized task list",
        ),
        EndpointSpec(
            suite="dashboard",
            method="GET",
            path="/api/v1/notifications",
            role="student",
            description="Student notification feed",
        ),
    ],
    "lists": [
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/sysadmin/users?limit=50",
            role="sysadmin",
            description="Paginated user list (system admin)",
        ),
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/admin/applications?limit=50",
            role="admin",
            description="Paginated admission applications list",
        ),
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/admin/all-documents?limit=500",
            role="admin",
            description="All documents across students (PLAN 8.4 budget)",
        ),
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/documents/my-documents",
            role="student",
            description="Student uploaded document collection",
        ),
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/tickets/my-tickets",
            role="student",
            description="Student support ticket list",
        ),
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/tickets/",
            role="admin",
            description="Staff support ticket queue",
        ),
        EndpointSpec(
            suite="lists",
            method="GET",
            path="/api/v1/messages/conversations",
            role="student",
            description="Messaging conversations list",
        ),
    ],
    "chat": [
        EndpointSpec(
            suite="chat",
            method="GET",
            path="/api/v1/chat/health",
            role="none",
            description="Chat and RAG vector store health check",
        ),
        EndpointSpec(
            suite="chat",
            method="POST",
            path="/api/v1/chat",
            role="student",
            payload={"message": "What documents are required for admission?"},
            description="AI agent chat message and RAG response",
        ),
    ],
    "docs": [
        EndpointSpec(
            suite="docs",
            method="GET",
            path="/api/v1/documents/my-documents",
            role="student",
            description="List student documents",
        ),
        EndpointSpec(
            suite="docs",
            method="GET",
            path="/api/v1/documents/checklist",
            role="student",
            description="Student document checklist",
        ),
        EndpointSpec(
            suite="docs",
            method="GET",
            path="/api/v1/knowledge/entries",
            role="student",
            description="Searchable knowledge base entries",
        ),
        EndpointSpec(
            suite="docs",
            method="GET",
            path="/api/v1/knowledge/stats",
            role="admin",
            description="Knowledge base statistics and embedding coverage",
        ),
    ],
    "health": [
        EndpointSpec(
            suite="health",
            method="GET",
            path="/api/v1/health",
            role="none",
            description="System dependency health check",
        ),
        EndpointSpec(
            suite="health",
            method="GET",
            path="/api/v1/chat/health",
            role="none",
            description="Agent and vector store health probe",
        ),
    ],
}


class PerfProbe:
    """Performance probe client and measurement runner."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        iterations: int = 5,
        warmup: int = 1,
        timeout: float = 15.0,
        admin_email: str = ROLE_CREDENTIALS["admin"][0],
        admin_password: str = ROLE_CREDENTIALS["admin"][1],
        student_email: str = ROLE_CREDENTIALS["student"][0],
        student_password: str = ROLE_CREDENTIALS["student"][1],
        in_process: bool = False,
        credentials: Optional[dict[str, tuple[str, str]]] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.iterations = max(1, iterations)
        self.warmup = max(0, warmup)
        self.timeout = timeout
        self.credentials = dict(ROLE_CREDENTIALS)
        self.credentials["admin"] = (admin_email, admin_password)
        self.credentials["student"] = (student_email, student_password)
        self.credentials.update(credentials or {})
        self.in_process = in_process

        self.tokens: dict[str, Optional[str]] = {role: None for role in self.credentials}
        self.tokens["none"] = None

        if self.in_process:
            # Import FastAPI app directly
            # Ensure PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION is set
            os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
            from app.main import _fastapi_app
            from starlette.testclient import TestClient
            self.client = TestClient(_fastapi_app, base_url="http://testserver")
        else:
            self.client = httpx.Client(base_url=self.base_url, timeout=self.timeout)

    def close(self):
        try:
            self.client.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def login(self, role: str) -> bool:
        """Authenticate user and store bearer token."""
        if role == "none":
            return True
        if self.tokens.get(role):
            return True

        if role not in self.credentials:
            return False
        email, password = self.credentials[role]

        try:
            # /auth/login takes a JSON EmailLoginRequest, not an OAuth2 form.
            resp = self.client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            )
            if resp.status_code == 200:
                data = resp.json()
                self.tokens[role] = data.get("access_token")
                return True
            print(
                f"[WARN] Login failed for {role} ({email}): HTTP {resp.status_code}",
                file=sys.stderr,
            )
            return False
        except Exception as e:
            print(f"[WARN] Failed to authenticate {role} ({email}): {e}", file=sys.stderr)
            return False

    def get_headers(self, role: str) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "Saarthi-PerfProbe/1.0",
        }
        token = self.tokens.get(role)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def probe_single(self, spec: EndpointSpec) -> tuple[float, int, Optional[int]]:
        """
        Execute a single request against the endpoint.
        Returns (duration_ms, status_code, sql_queries_count).
        """
        headers = self.get_headers(spec.role)
        t0 = time.perf_counter()
        try:
            if spec.method == "GET":
                resp = self.client.get(spec.path, headers=headers)
            elif spec.method == "POST":
                resp = self.client.post(spec.path, json=spec.payload or {}, headers=headers)
            elif spec.method == "PUT":
                resp = self.client.put(spec.path, json=spec.payload or {}, headers=headers)
            elif spec.method == "DELETE":
                resp = self.client.delete(spec.path, headers=headers)
            else:
                raise ValueError(f"Unsupported method: {spec.method}")

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            status_code = resp.status_code
            sql_queries_header = resp.headers.get("X-SQL-Queries")
            sql_count = int(sql_queries_header) if sql_queries_header is not None else None
            return elapsed_ms, status_code, sql_count
        except Exception as e:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            print(f"[WARN] Probe exception on {spec.method} {spec.path}: {e}", file=sys.stderr)
            return elapsed_ms, 599, None

    def run_endpoint(self, spec: EndpointSpec) -> ProbeMetric:
        """Run warmup and timed iterations for a single endpoint."""
        # Ensure login for role if needed
        if spec.role != "none" and not self.tokens.get(spec.role):
            self.login(spec.role)

        # Warmup iterations
        for _ in range(self.warmup):
            self.probe_single(spec)

        latencies: list[float] = []
        statuses: list[int] = []
        sql_counts: list[int] = []
        errors = 0

        for _ in range(self.iterations):
            duration_ms, status, sql_cnt = self.probe_single(spec)
            latencies.append(round(duration_ms, 2))
            statuses.append(status)
            if sql_cnt is not None:
                sql_counts.append(sql_cnt)
            if status >= 400:
                errors += 1

        primary_status = statuses[-1] if statuses else 0
        min_ms = round(min(latencies), 2) if latencies else 0.0
        max_ms = round(max(latencies), 2) if latencies else 0.0
        mean_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        p50_ms = percentile(latencies, 50.0)
        p95_ms = percentile(latencies, 95.0)

        # Format SQL queries column
        sql_summary = None
        if sql_counts:
            min_q = min(sql_counts)
            max_q = max(sql_counts)
            if min_q == max_q:
                sql_summary = str(min_q)
            else:
                sql_summary = f"{min_q}-{max_q}"

        return ProbeMetric(
            suite=spec.suite,
            method=spec.method,
            path=spec.path,
            status_code=primary_status,
            iterations=self.iterations,
            min_ms=min_ms,
            p50_ms=p50_ms,
            p95_ms=p95_ms,
            max_ms=max_ms,
            mean_ms=mean_ms,
            sql_queries=sql_summary,
            errors=errors,
            raw_latencies=latencies,
        )

    def run_suite(self, suite_name: str, suite_pause: float = 0.0) -> list[ProbeMetric]:
        """Run all endpoints within a suite or 'all'.

        ``suite_pause`` sleeps between suites of an ``all`` run so each suite
        starts with an empty RateLimitMiddleware window (200 req/60 s per IP)
        instead of measuring 429s.
        """
        if suite_name == "all":
            suites = ["dashboard", "lists", "chat", "docs", "health"]
        elif suite_name in SUITE_DEFINITIONS:
            suites = [suite_name]
        else:
            raise ValueError(f"Unknown suite '{suite_name}'. Choose from: {list(SUITE_DEFINITIONS.keys()) + ['all']}")

        results: list[ProbeMetric] = []
        for index, name in enumerate(suites):
            if index and suite_pause > 0:
                time.sleep(suite_pause)
            for spec in SUITE_DEFINITIONS[name]:
                results.append(self.run_endpoint(spec))
        return results

    def format_markdown(self, metrics: list[ProbeMetric], suite_name: str) -> str:
        """Format metrics into a GitHub-style markdown table."""
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        lines = [
            "# Saarthi Performance Probe Results",
            "",
            f"- **Timestamp**: {now_utc}",
            f"- **Base URL**: {self.base_url if not self.in_process else 'in-process ASGI'}",
            f"- **Suite**: `{suite_name}`",
            f"- **Iterations**: {self.iterations} (warmup: {self.warmup})",
            "",
            "| Suite | Method | Endpoint | Status | Iterations | Min (ms) | p50 (ms) | p95 (ms) | Max (ms) | Mean (ms) | SQL Queries | Errors |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for m in metrics:
            sql_str = m.sql_queries if m.sql_queries is not None else "-"
            lines.append(
                f"| {m.suite} | {m.method} | `{m.path}` | {m.status_code} | {m.iterations} | "
                f"{m.min_ms:.2f} | {m.p50_ms:.2f} | {m.p95_ms:.2f} | {m.max_ms:.2f} | {m.mean_ms:.2f} | "
                f"{sql_str} | {m.errors} |"
            )
        lines.append("")
        return "\n".join(lines)

    def format_json(self, metrics: list[ProbeMetric], suite_name: str) -> str:
        data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "base_url": self.base_url if not self.in_process else "in-process",
            "suite": suite_name,
            "iterations": self.iterations,
            "warmup": self.warmup,
            "metrics": [
                {
                    "suite": m.suite,
                    "method": m.method,
                    "path": m.path,
                    "status_code": m.status_code,
                    "iterations": m.iterations,
                    "min_ms": m.min_ms,
                    "p50_ms": m.p50_ms,
                    "p95_ms": m.p95_ms,
                    "max_ms": m.max_ms,
                    "mean_ms": m.mean_ms,
                    "sql_queries": m.sql_queries,
                    "errors": m.errors,
                    "raw_latencies": m.raw_latencies,
                }
                for m in metrics
            ],
        }
        return json.dumps(data, indent=2)

    def format_csv(self, metrics: list[ProbeMetric]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Suite", "Method", "Endpoint", "Status", "Iterations",
            "Min_ms", "p50_ms", "p95_ms", "Max_ms", "Mean_ms", "SQL_Queries", "Errors",
        ])
        for m in metrics:
            writer.writerow([
                m.suite, m.method, m.path, m.status_code, m.iterations,
                m.min_ms, m.p50_ms, m.p95_ms, m.max_ms, m.mean_ms,
                m.sql_queries or "", m.errors,
            ])
        return output.getvalue()


def main():
    parser = argparse.ArgumentParser(
        description="Saarthi Performance Probe Harness — Benchmark endpoints and measure SQL query counts."
    )
    parser.add_argument(
        "--suite",
        choices=["dashboard", "lists", "chat", "docs", "health", "all"],
        default="all",
        help="Endpoint suite to probe (default: all)",
    )
    parser.add_argument(
        "-n", "--iterations",
        type=int,
        default=5,
        help="Number of timed iterations per endpoint (default: 5)",
    )
    parser.add_argument(
        "-w", "--warmup",
        type=int,
        default=1,
        help="Number of warmup iterations per endpoint (default: 1)",
    )
    parser.add_argument(
        "--base-url",
        default=os.getenv("BACKEND_URL", "http://localhost:8000"),
        help="API Base URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--in-process",
        action="store_true",
        help="Execute in-process using direct ASGI transport without external server",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json", "csv"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument(
        "-o", "--output",
        help="File path to save output (default: print to stdout)",
    )
    parser.add_argument(
        "--admin-email",
        default="admin@saarthi.dev",
        help="Admin user email for authentication",
    )
    parser.add_argument(
        "--admin-password",
        default="Admin@123",
        help="Admin user password for authentication",
    )
    parser.add_argument(
        "--student-email",
        default="student@saarthi.dev",
        help="Student user email for authentication",
    )
    parser.add_argument(
        "--student-password",
        default="Student@123",
        help="Student user password for authentication",
    )
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="Exit with non-zero status if any endpoint encounters an error",
    )
    parser.add_argument(
        "--suite-pause",
        type=float,
        default=0.0,
        help="Seconds to wait between suites of an 'all' run (use 61 to clear the rate-limit window)",
    )

    args = parser.parse_args()

    probe = PerfProbe(
        base_url=args.base_url,
        iterations=args.iterations,
        warmup=args.warmup,
        admin_email=args.admin_email,
        admin_password=args.admin_password,
        student_email=args.student_email,
        student_password=args.student_password,
        in_process=args.in_process,
    )

    try:
        metrics = probe.run_suite(args.suite, suite_pause=args.suite_pause)

        if args.format == "markdown":
            formatted = probe.format_markdown(metrics, args.suite)
        elif args.format == "json":
            formatted = probe.format_json(metrics, args.suite)
        elif args.format == "csv":
            formatted = probe.format_csv(metrics)
        else:
            formatted = probe.format_markdown(metrics, args.suite)

        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(formatted)
            print(f"Results written to {args.output}")
        else:
            print(formatted)

        if args.fail_on_error and any(m.errors > 0 for m in metrics):
            sys.exit(1)

    finally:
        probe.close()


if __name__ == "__main__":
    main()
