"""
Phase 5: High-Concurrency Load, Throughput, and Latency Benchmarks.
Tests:
- §1.1: Read-heavy CRUD throughput & latency (20 Virtual Users, 100+ requests)
- §1.2: Bcrypt CPU Saturation & Auth Latency Curve
- Endpoint Latency Percentiles: min, p50, p90, p95, p99, max
- System Throughput (Requests Per Second)
"""

import time
import asyncio
from typing import Dict, Any, List

import httpx

from tests.quantitative.helpers import (
    get_async_test_client,
    get_benchmark_auth_headers,
    calculate_latencies,
    BenchmarkTimer,
    BENCHMARK_PASSWORD,
)


async def run_endpoint_load_benchmark(
    endpoint: str,
    method: str = "GET",
    headers: Dict[str, str] = None,
    payload: Dict[str, Any] = None,
    total_requests: int = 100,
    concurrency: int = 20,
) -> Dict[str, Any]:
    """
    Execute high-concurrency load test against a specific endpoint using asyncio worker pool.
    """
    latencies_ms = []
    status_codes = []
    errors = 0

    semaphore = asyncio.Semaphore(concurrency)

    async def worker(client: httpx.AsyncClient, vu_id: int):
        nonlocal errors
        vu_headers = dict(headers or {})
        vu_headers["X-Forwarded-For"] = f"10.200.{vu_id % concurrency}.1"
        async with semaphore:
            with BenchmarkTimer() as timer:
                try:
                    if method == "GET":
                        res = await client.get(endpoint, headers=vu_headers)
                    elif method == "POST":
                        res = await client.post(endpoint, headers=vu_headers, json=payload)
                    else:
                        raise ValueError(f"Unsupported method: {method}")
                    status_codes.append(res.status_code)
                    if res.status_code >= 500:
                        errors += 1
                except Exception as e:
                    errors += 1
                    status_codes.append(500)
            latencies_ms.append(timer.duration_ms)

    start_time = time.perf_counter()
    async with get_async_test_client(timeout=30.0) as client:
        tasks = [worker(client, i) for i in range(total_requests)]
        await asyncio.gather(*tasks)
    total_time_s = time.perf_counter() - start_time

    rps = total_requests / total_time_s if total_time_s > 0 else 0
    error_rate = (errors / total_requests) * 100.0 if total_requests > 0 else 0.0
    stats = calculate_latencies(latencies_ms)

    return {
        "endpoint": endpoint,
        "method": method,
        "total_requests": total_requests,
        "concurrency": concurrency,
        "total_time_s": round(total_time_s, 2),
        "requests_per_second": round(rps, 2),
        "error_count": errors,
        "error_rate_pct": round(error_rate, 2),
        "latencies_ms": stats,
        "status": "PASS" if error_rate == 0.0 and stats["p95"] < 1000.0 else "WARN",
    }


async def run_bcrypt_auth_saturation_benchmark() -> Dict[str, Any]:
    """
    Benchmark bcrypt password verification latency under sequential vs concurrent load.
    Demonstrates event-loop latency curve under CPU-intensive crypto hashing.
    """
    # 1. Sequential baseline (1 worker)
    seq_latencies = []
    async with get_async_test_client() as client:
        for _ in range(5):
            with BenchmarkTimer() as timer:
                res = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "bench_student@saarthi.dev", "password": BENCHMARK_PASSWORD},
                )
            seq_latencies.append(timer.duration_ms)

    # 2. Concurrent burst (5 simultaneous bcrypt verifications)
    concurrent_latencies = []
    async def login_task(client: httpx.AsyncClient):
        with BenchmarkTimer() as timer:
            res = await client.post(
                "/api/v1/auth/login",
                json={"email": "bench_student@saarthi.dev", "password": BENCHMARK_PASSWORD},
            )
        concurrent_latencies.append(timer.duration_ms)

    async with get_async_test_client() as client:
        await asyncio.gather(*[login_task(client) for _ in range(5)])

    seq_stats = calculate_latencies(seq_latencies)
    conc_stats = calculate_latencies(concurrent_latencies)

    return {
        "sequential_p50_ms": seq_stats["p50"],
        "concurrent_p50_ms": conc_stats["p50"],
        "concurrent_p95_ms": conc_stats["p95"],
        "sequential_stats": seq_stats,
        "concurrent_stats": conc_stats,
        "status": "PASS" if conc_stats["p95"] < 3000.0 else "WARN",
    }


async def run_all_load_benchmarks() -> Dict[str, Any]:
    print("\n" + "=" * 60)
    print("  PHASE 5: HIGH-CONCURRENCY LOAD & THROUGHPUT BENCHMARKS")
    print("=" * 60)

    auth_headers = await get_benchmark_auth_headers()
    student_headers = auth_headers["student"]
    admin_headers = auth_headers["admin"]

    scenarios = [
        # (name, endpoint, method, headers, payload, total_req, concurrency)
        (
            "Read-Heavy: Student Tasks",
            "/api/v1/tasks/user-tasks",
            "GET",
            student_headers,
            None,
            100,
            20,
        ),
        (
            "Read-Heavy: Notifications Inbox",
            "/api/v1/notifications",
            "GET",
            student_headers,
            None,
            100,
            20,
        ),
        (
            "Complex Aggregation: Admin Dashboard",
            "/api/v1/admin/dashboard",
            "GET",
            admin_headers,
            None,
            50,
            10,
        ),
        (
            "Infrastructure Health Endpoint",
            "/api/v1/health",
            "GET",
            None,
            None,
            100,
            25,
        ),
    ]

    results = {}
    for name, endpoint, method, headers, payload, total_req, conc in scenarios:
        print(f"\n[Load Test] {name} ({total_req} reqs @ {conc} VUs)...")
        res = await run_endpoint_load_benchmark(
            endpoint=endpoint,
            method=method,
            headers=headers,
            payload=payload,
            total_requests=total_req,
            concurrency=conc,
        )
        print(f"  -> Throughput: {res['requests_per_second']} req/sec")
        print(f"  -> Latency: p50={res['latencies_ms']['p50']}ms | p95={res['latencies_ms']['p95']}ms | max={res['latencies_ms']['max']}ms")
        print(f"  -> Error Rate: {res['error_rate_pct']}% ({res['error_count']} failed)")
        results[name] = res

    print("\n[Auth Stress] Benchmarking Bcrypt Latency Curve...")
    bcrypt_res = await run_bcrypt_auth_saturation_benchmark()
    print(f"  -> 1 VU Bcrypt Latency (p50): {bcrypt_res['sequential_p50_ms']} ms")
    print(f"  -> 5 VUs Concurrent Bcrypt (p95): {bcrypt_res['concurrent_p95_ms']} ms")
    results["bcrypt_curve"] = bcrypt_res

    return results


if __name__ == "__main__":
    asyncio.run(run_all_load_benchmarks())
