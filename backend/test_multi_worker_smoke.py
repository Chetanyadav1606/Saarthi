"""
H-07: Multi-Worker Mode & Process-Local State Verification Suite.

Simulates two concurrent worker processes (Worker 1 and Worker 2) against the
shared PostgreSQL database and Redis state to verify distributed correctness:
1. Distributed Job Claiming: Worker 1 claims a job; Worker 2 is locked out.
2. Cross-Worker Crash Recovery: Worker 1 abandons an expired lease; Worker 2 claims/recovers it.
3. Cache Coherence: Worker 1 sets cache; Worker 2 invalidates; Worker 1 reads miss.
4. Rate Limiting Synchronization: Worker 1 and Worker 2 share sliding window quotas.
"""

import time
import uuid
from datetime import datetime, timedelta
import pytest
import pytest_asyncio
from sqlmodel import select

from app.database import engine, async_session
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJob, DocumentJobStatus
from app.services.extraction.document_job_worker import DocumentJobWorker, InMemoryJobBroker
from app.services.core.cache_service import CacheService
from app.middleware.ratelimit import RateLimitMiddleware


class MockAsyncRedis:
    """In-memory shared Redis key-value store for worker simulation."""
    def __init__(self):
        self.store = {}
        self.ttls = {}

    async def get(self, key: str):
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int = None):
        self.store[key] = value
        if ex is not None:
            self.ttls[key] = ex
        return True

    async def delete(self, *keys: str):
        count = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                self.ttls.pop(k, None)
                count += 1
        return count

    async def scan_iter(self, match: str = None):
        prefix = match.rstrip("*") if match else ""
        for k in list(self.store.keys()):
            if k.startswith(prefix):
                yield k


class MockRedisZSet:
    """In-memory stub implementing Redis ZSET operations and eval for sliding window."""
    def __init__(self):
        self.sets = {}
        self.ttls = {}

    async def eval(self, script: str, numkeys: int, *args):
        key = args[0]
        now = float(args[1])
        window_start = float(args[2])
        max_req = int(args[3])
        member = args[5]

        if key not in self.sets:
            self.sets[key] = {}

        # Remove scores <= window_start
        to_del = [m for m, s in self.sets[key].items() if s <= window_start]
        for m in to_del:
            del self.sets[key][m]

        count = len(self.sets[key])
        if count < max_req:
            self.sets[key][member] = now
            return 1
        return 0


@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_pool():
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def worker_test_data():
    async with async_session() as session:
        user = User(
            email=f"h07-worker-{uuid.uuid4().hex}@example.com",
            full_name="Multi-Worker Test User",
            google_id=f"h07-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
        )
        session.add(user)
        await session.flush()

        doc = Document(
            user_id=user.id,
            filename="multi_worker_test.pdf",
            original_filename="multi_worker_test.pdf",
            file_path="/tmp/multi_worker_test.pdf",
            file_type="application/pdf",
            file_size_bytes=1024,
            document_type="aadhaar",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(user)
        await session.refresh(doc)

        yield {"user_id": user.id, "doc_id": doc.id}

        # Cleanup
        existing_jobs = (await session.execute(
            select(DocumentJob).where(DocumentJob.document_id == doc.id)
        )).scalars().all()
        for j in existing_jobs:
            await session.delete(j)

        d = await session.get(Document, doc.id)
        if d:
            await session.delete(d)
        u = await session.get(User, user.id)
        if u:
            await session.delete(u)
        await session.commit()


@pytest.mark.asyncio
async def test_multi_worker_job_claim_mutual_exclusion(worker_test_data):
    """Worker 1 claims a job; Worker 2 cannot claim it concurrently."""
    broker_1 = InMemoryJobBroker()
    worker_1 = DocumentJobWorker(broker=broker_1)

    broker_2 = InMemoryJobBroker()
    worker_2 = DocumentJobWorker(broker=broker_2)

    doc_id = worker_test_data["doc_id"]
    user_id = worker_test_data["user_id"]

    async with async_session() as session:
        # Worker 1 creates the job
        job = await worker_1.create_job(session, doc_id, user_id)
        await session.commit()
        assert job.status == DocumentJobStatus.PENDING

        # Worker 1 acquires the lease
        claim_1 = await worker_1.claim_job(session, job.id, lease_seconds=60)
        assert claim_1 is not None
        assert claim_1.status == DocumentJobStatus.RUNNING

        # Worker 2 attempts to claim the same job -> must return None (locked)
        claim_2 = await worker_2.claim_job(session, job.id, lease_seconds=60)
        assert claim_2 is None, "Worker 2 must not claim a job leased by Worker 1"


@pytest.mark.asyncio
async def test_multi_worker_crash_recovery_across_instances(worker_test_data):
    """Worker 1 crashes leaving an expired lease; Worker 2 recovers it."""
    broker_1 = InMemoryJobBroker()
    worker_1 = DocumentJobWorker(broker=broker_1)

    broker_2 = InMemoryJobBroker()
    worker_2 = DocumentJobWorker(broker=broker_2)

    doc_id = worker_test_data["doc_id"]
    user_id = worker_test_data["user_id"]

    async with async_session() as session:
        job = await worker_1.create_job(session, doc_id, user_id)
        await session.commit()

        # Simulate Worker 1 claiming and crashing with an expired lease
        claimed = await worker_1.claim_job(session, job.id, lease_seconds=60)
        assert claimed is not None

        # Manually expire the lease into the past
        claimed.lease_until = datetime.utcnow() - timedelta(minutes=5)
        session.add(claimed)
        await session.commit()

        # Worker 2 starts up and runs recovery
        recovered = await worker_2.recover_stale_jobs(session)
        assert recovered >= 1

        # Verify job is re-queued to PENDING and enqueued in Worker 2's broker
        await session.refresh(claimed)
        assert claimed.status == DocumentJobStatus.PENDING
        dequeued = await broker_2.get_next_job()
        assert dequeued == job.id


@pytest.mark.asyncio
async def test_multi_worker_cache_coherence():
    """Worker 1 writes to shared cache; Worker 2 invalidates; Worker 1 sees miss."""
    shared_redis = MockAsyncRedis()
    cache_worker_1 = CacheService(client=shared_redis)
    cache_worker_2 = CacheService(client=shared_redis)

    key = f"h07:multi_worker:{uuid.uuid4().hex}"
    value = {"state": "active", "worker": 1}

    # Worker 1 writes
    await cache_worker_1.set(key, value, ttl=60)
    cached_val = await cache_worker_1.get(key)
    assert cached_val == value

    # Worker 2 invalidates
    await cache_worker_2.delete(key)

    # Worker 1 reads miss
    miss = await cache_worker_1.get(key)
    assert miss is None


@pytest.mark.asyncio
async def test_multi_worker_rate_limiting_shared_quota():
    """Simulated Worker 1 and Worker 2 enforce a shared rate limiting window."""
    shared_redis = MockRedisZSet()
    app_stub = None

    mw_1 = RateLimitMiddleware(app=app_stub, max_requests=3, window_seconds=60, redis_client=shared_redis)
    mw_2 = RateLimitMiddleware(app=app_stub, max_requests=3, window_seconds=60, redis_client=shared_redis)

    key = "rl:192.168.1.105"
    now = time.time()
    window_start = now - 60

    allowed_1 = await mw_1._check_redis(mw_1._custom_redis, key, now, window_start)
    allowed_2 = await mw_2._check_redis(mw_2._custom_redis, key, now, window_start)
    allowed_3 = await mw_1._check_redis(mw_1._custom_redis, key, now, window_start)
    # 4th request from either worker should exceed max_requests=3
    blocked_4 = await mw_2._check_redis(mw_2._custom_redis, key, now, window_start)

    assert allowed_1 is True
    assert allowed_2 is True
    assert allowed_3 is True
    assert blocked_4 is False, "Shared Redis rate limiter must block when quota is exhausted across workers"

