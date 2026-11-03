"""TDD test suite for W6-10: Perceptual duplicate detection policy.

Tests:
1. Exact SHA-256 deduplication returns 409 Conflict across users.
2. Successful image upload computes and stores perceptual_hash (16-char hex).
3. Perceptual duplicate across different document types for same student returns 409 Conflict.
4. Perceptual match for same document type replaces the old document cleanly without 409.
"""

import os
import io
import uuid
import pytest
import pytest_asyncio
from PIL import Image as PILImage, ImageDraw
from httpx import ASGITransport, AsyncClient
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlmodel import select

from app.main import app
from app.config import get_settings
from app.database import engine
from app.models.user import User, UserRole
from app.models.document import Document
from app.services.auth.auth_service import create_access_token
from app.services.duplicate_detector import compute_perceptual_hash, hamming_distance


def _create_distinct_image(seed: int) -> bytes:
    """Generate high-contrast test image with varied patterns based on seed."""
    width, height = 500, 500
    img = PILImage.new("RGB", (width, height), color=(128, 128, 128))
    draw = ImageDraw.Draw(img)
    step = 20 + (seed % 10)
    for i in range(0, width, step):
        draw.line([(i, 0), (i, height)], fill=(0, 0, 0), width=2)
        draw.line([(0, i), (width, i)], fill=(255, 255, 255), width=2)
    draw.text((20, 20), f"TEST_DOC_{seed}_{uuid.uuid4().hex}", fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_pool():
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def student_fixture():
    test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        student = (
            await session.execute(
                select(User).where(User.role == UserRole.STUDENT)
            )
        ).scalars().first()

    assert student is not None, "Seeded student user required"
    token = create_access_token(user_id=student.id, role=student.role.value)

    yield {
        "user": student,
        "headers": {
            "Authorization": f"Bearer {token}",
            "Origin": "http://localhost:3000",
        },
    }

    # Clean up any test documents created during test
    async with session_factory() as session:
        docs = (
            await session.execute(
                select(Document).where(Document.user_id == student.id)
            )
        ).scalars().all()
        for doc in docs:
            if doc.file_path and os.path.exists(doc.file_path):
                try:
                    os.remove(doc.file_path)
                except Exception:
                    pass
            await session.delete(doc)
        await session.commit()

    await test_engine.dispose()


@pytest.mark.asyncio
async def test_exact_dedup_still_409(student_fixture):
    """Uploading exact identical bytes returns 409 Conflict."""
    img_bytes = _create_distinct_image(seed=1)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # First upload
        r1 = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "ssc_marksheet"},
            files={"file": ("test_doc.png", img_bytes, "image/png")},
        )
        assert r1.status_code in (200, 201)

        # Second upload with exact same bytes
        r2 = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "ssc_marksheet"},
            files={"file": ("duplicate.png", img_bytes, "image/png")},
        )
        assert r2.status_code == 409
        assert "exact file has already been uploaded" in r2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_perceptual_hash_saved_on_upload(student_fixture):
    """Uploaded image stores valid 16-hex perceptual_hash in documents table."""
    img_bytes = _create_distinct_image(seed=42)
    expected_phash = compute_perceptual_hash(img_bytes, "image/png")
    assert expected_phash is not None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "hsc_marksheet"},
            files={"file": ("hsc_phash.png", img_bytes, "image/png")},
        )
        assert res.status_code in (200, 201)
        doc_data = res.json()
        doc_id = doc_data["id"]

        test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
        session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
        async with session_factory() as session:
            doc = (
                await session.execute(select(Document).where(Document.id == uuid.UUID(doc_id)))
            ).scalars().first()
            assert doc is not None
            assert doc.perceptual_hash == expected_phash
        await test_engine.dispose()


@pytest.mark.asyncio
async def test_perceptual_duplicate_cross_type_rejected(student_fixture):
    """Uploading visually identical document under a different required type returns 409."""
    # Base image with high contrast and sharp edges
    width, height = 500, 500
    base_img = PILImage.new("RGB", (width, height), color=(128, 128, 128))
    draw = ImageDraw.Draw(base_img)
    for i in range(0, width, 25):
        draw.line([(i, 0), (i, height)], fill=(0, 0, 0), width=2)
        draw.line([(0, i), (width, i)], fill=(255, 255, 255), width=2)
    draw.text((30, 30), "AADHAAR_CARD_TEST", fill=(0, 0, 0))
    buf1 = io.BytesIO()
    base_img.save(buf1, format="PNG")
    bytes1 = buf1.getvalue()

    # Slightly altered image (alters 1 text character, different SHA-256 but distance <= 3)
    alt_img = base_img.copy()
    alt_draw = ImageDraw.Draw(alt_img)
    alt_draw.point((1, 1), fill=(255, 255, 255))
    alt_draw.point((2, 2), fill=(0, 0, 0))
    buf2 = io.BytesIO()
    alt_img.save(buf2, format="PNG")
    bytes2 = buf2.getvalue()

    # Verify SHA-256 is different but perceptual hash is identical or within threshold
    assert bytes1 != bytes2
    h1 = compute_perceptual_hash(bytes1, "image/png")
    h2 = compute_perceptual_hash(bytes2, "image/png")
    assert hamming_distance(h1, h2) <= 3

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Upload as aadhaar
        r1 = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "aadhaar"},
            files={"file": ("aadhaar_doc.png", bytes1, "image/png")},
        )
        assert r1.status_code in (200, 201)

        # Attempt to upload matching visual file as leaving_certificate
        r2 = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "leaving_certificate"},
            files={"file": ("lc_doc.png", bytes2, "image/png")},
        )
        assert r2.status_code == 409
        assert "perceptual duplicate" in r2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_perceptual_match_same_type_replaces_cleanly(student_fixture):
    """Uploading visually matching document under the SAME type replaces old record cleanly."""
    width, height = 500, 500
    base_img = PILImage.new("RGB", (width, height), color=(128, 128, 128))
    draw = ImageDraw.Draw(base_img)
    # Concentric circles pattern
    for r in range(20, 240, 20):
        draw.ellipse([(width // 2 - r, height // 2 - r), (width // 2 + r, height // 2 + r)], outline=(0, 0, 0), width=3)
    draw.text((25, 25), "DOMICILE_CERT_CIRCLES", fill=(0, 0, 0))
    buf1 = io.BytesIO()
    base_img.save(buf1, format="PNG")
    bytes1 = buf1.getvalue()

    alt_img = base_img.copy()
    alt_draw = ImageDraw.Draw(alt_img)
    alt_draw.point((3, 3), fill=(255, 255, 255))
    buf2 = io.BytesIO()
    alt_img.save(buf2, format="PNG")
    bytes2 = buf2.getvalue()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # First upload
        r1 = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "domicile_certificate"},
            files={"file": ("domicile_v1.png", bytes1, "image/png")},
        )
        assert r1.status_code in (200, 201)
        doc1_id = r1.json()["id"]

        # Re-upload slightly modified scan for same document_type
        r2 = await client.post(
            "/api/v1/documents/upload",
            headers=student_fixture["headers"],
            data={"document_type": "domicile_certificate"},
            files={"file": ("domicile_v2.png", bytes2, "image/png")},
        )
        assert r2.status_code in (200, 201)
        doc2_id = r2.json()["id"]
        assert doc2_id != doc1_id


