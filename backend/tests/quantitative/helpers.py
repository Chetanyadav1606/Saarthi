"""
Quantitative Testing Utilities and Test Harness Helpers.
Provides:
- Benchmark user provisioning (5 isolated test roles)
- JWT token minting & authentication helpers
- High-resolution timing and percentile calculation
- Async client transport configuration
"""

import time
import uuid
import asyncio
from typing import List, Dict, Any, Tuple
import numpy as np

import httpx
from sqlmodel import select

from app.main import app
from app.database import async_session
from app.models.user import User, UserRole, OnboardingStage
from app.services.auth.auth_service import hash_password, create_access_token

BENCHMARK_PASSWORD = "Bench@123"

BENCHMARK_USERS = {
    "student": {
        "email": "bench_student@saarthi.dev",
        "full_name": "Benchmark Student",
        "role": UserRole.STUDENT,
        "stage": OnboardingStage.PRE_ADMISSION,
    },
    "mentor": {
        "email": "bench_mentor@saarthi.dev",
        "full_name": "Benchmark Mentor",
        "role": UserRole.MENTOR,
        "stage": OnboardingStage.COMPLETED,
    },
    "department_coordinator": {
        "email": "bench_coord@saarthi.dev",
        "full_name": "Benchmark Coordinator",
        "role": UserRole.DEPARTMENT_COORDINATOR,
        "stage": OnboardingStage.COMPLETED,
    },
    "admin": {
        "email": "bench_admin@saarthi.dev",
        "full_name": "Benchmark Admin",
        "role": UserRole.ADMIN,
        "stage": OnboardingStage.COMPLETED,
    },
    "system_admin": {
        "email": "bench_sysadmin@saarthi.dev",
        "full_name": "Benchmark SysAdmin",
        "role": UserRole.SYSTEM_ADMIN,
        "stage": OnboardingStage.COMPLETED,
        "is_system_admin": True,
    },
}


async def ensure_benchmark_users() -> Dict[str, User]:
    """Ensure dedicated benchmark users exist in the database with known credentials."""
    users_by_role = {}
    async with async_session() as session:
        for role_key, user_data in BENCHMARK_USERS.items():
            result = await session.execute(
                select(User).where(User.email == user_data["email"])
            )
            user = result.scalar_one_or_none()
            if not user:
                user = User(
                    email=user_data["email"],
                    full_name=user_data["full_name"],
                    google_id=f"bench-seed-{role_key}",
                    hashed_password=hash_password(BENCHMARK_PASSWORD),
                    role=user_data["role"],
                    stage=user_data.get("stage", OnboardingStage.COMPLETED),
                    is_system_admin=user_data.get("is_system_admin", False),
                )
                session.add(user)
                await session.flush()
            else:
                user.hashed_password = hash_password(BENCHMARK_PASSWORD)
                user.role = user_data["role"]
                if "is_system_admin" in user_data:
                    user.is_system_admin = user_data["is_system_admin"]
                session.add(user)
                await session.flush()
            users_by_role[role_key] = user
        await session.commit()
    return users_by_role


def get_token_for_user(user: User) -> str:
    """Generate a valid JWT access token for a user."""
    return create_access_token(user_id=user.id, role=user.role.value)


async def get_benchmark_auth_headers() -> Dict[str, Dict[str, str]]:
    """Return Authorization headers for all 5 benchmark roles."""
    users = await ensure_benchmark_users()
    headers = {}
    for role_key, user in users.items():
        token = get_token_for_user(user)
        headers[role_key] = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
    return headers


def get_async_test_client(timeout: float = 30.0) -> httpx.AsyncClient:
    """Return an httpx AsyncClient connected directly to the FastAPI app via ASGITransport."""
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test", timeout=timeout)


def calculate_latencies(latencies_ms: List[float]) -> Dict[str, float]:
    """Calculate min, max, mean, p50, p90, p95, p99 from a list of latencies in ms."""
    if not latencies_ms:
        return {"min": 0, "max": 0, "mean": 0, "p50": 0, "p90": 0, "p95": 0, "p99": 0}
    arr = np.array(latencies_ms)
    return {
        "min": round(float(np.min(arr)), 2),
        "max": round(float(np.max(arr)), 2),
        "mean": round(float(np.mean(arr)), 2),
        "p50": round(float(np.percentile(arr, 50)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "p99": round(float(np.percentile(arr, 99)), 2),
    }


class BenchmarkTimer:
    """Context manager for high-resolution execution timing in milliseconds."""

    def __enter__(self):
        self.start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end = time.perf_counter()
        self.duration_ms = (self.end - self.start) * 1000.0
