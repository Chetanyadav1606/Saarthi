"""
Benchmark script for measuring cold start time (W1-10 / P1.1).
Measures module import time, lifespan startup time, and time to first 200 response
on /api/v1/health/live and /api/v1/health.
"""

import time
import asyncio
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))


def measure():
    t_start = time.perf_counter()

    # 1. Measure module import time
    import app.main as m
    t_imported = time.perf_counter()
    import_time = t_imported - t_start

    # 2. Run lifespan boot and probe /api/v1/health/live
    from starlette.testclient import TestClient

    async def run_lifespan_and_probe():
        t_life_start = time.perf_counter()
        async with m.lifespan(m._fastapi_app):
            t_life_done = time.perf_counter()
            client = TestClient(m.app)
            
            # Liveness probe (cheap, W1-06)
            t_live_start = time.perf_counter()
            res_live = client.get("/api/v1/health/live")
            t_live_done = time.perf_counter()
            
            # Full health probe (readiness / baseline comparison)
            t_health_start = time.perf_counter()
            res_health = client.get("/api/v1/health")
            t_health_done = time.perf_counter()
            
            return {
                "lifespan_s": t_life_done - t_life_start,
                "live_status": res_live.status_code,
                "live_latency_ms": (t_live_done - t_live_start) * 1000,
                "health_status": res_health.status_code,
                "health_latency_ms": (t_health_done - t_health_start) * 1000,
            }

    boot_metrics = asyncio.run(run_lifespan_and_probe())

    total_to_live = (t_imported - t_start) + boot_metrics["lifespan_s"] + (boot_metrics["live_latency_ms"] / 1000)
    total_to_health = (t_imported - t_start) + boot_metrics["lifespan_s"] + (boot_metrics["health_latency_ms"] / 1000)

    print("--- Cold Start Measurement ---")
    print(f"Module import time:       {import_time:.2f} s")
    print(f"Lifespan startup time:    {boot_metrics['lifespan_s']:.2f} s")
    print(f"Liveness probe latency:   {boot_metrics['live_latency_ms']:.1f} ms (HTTP {boot_metrics['live_status']})")
    print(f"Full health probe:        {boot_metrics['health_latency_ms']:.1f} ms (HTTP {boot_metrics['health_status']})")
    print(f"Total time to first 200 (live):   {total_to_live:.2f} s")
    print(f"Total time to health 200:         {total_to_health:.2f} s")
    return {
        "import_s": import_time,
        "lifespan_s": boot_metrics["lifespan_s"],
        "live_ms": boot_metrics["live_latency_ms"],
        "health_ms": boot_metrics["health_latency_ms"],
        "total_to_live_s": total_to_live,
        "total_to_health_s": total_to_health,
    }


if __name__ == "__main__":
    measure()

