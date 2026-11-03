"""
Duplicate Document Detector Service.

Uses Perceptual Difference Hashing (dHash) to fingerprint uploaded documents
(images and PDFs) and detect duplicate or cross-uploaded documents across
a student's profile.
"""

import io
import uuid
import logging
from typing import Optional, Tuple
from PIL import Image
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document

logger = logging.getLogger(__name__)

# Maximum Hamming distance (out of 64 bits) to classify documents as identical
DUPLICATE_HAMMING_THRESHOLD = 5


def compute_dhash_from_image(image: Image.Image, hash_size: int = 8) -> str:
    """
    Compute 64-bit difference hash (dHash) from a PIL Image.
    Returns 16-character hexadecimal string.
    """
    if image.mode != "L":
        image = image.convert("L")

    # Resize to (hash_size + 1, hash_size) -> (9, 8)
    resized = image.resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.getdata())

    # Compare adjacent pixels in each row
    difference = []
    width = hash_size + 1
    for row in range(hash_size):
        row_start = row * width
        for col in range(hash_size):
            pixel_left = pixels[row_start + col]
            pixel_right = pixels[row_start + col + 1]
            difference.append(pixel_left > pixel_right)

    # Convert boolean list to 64-bit integer, then to 16 hex chars
    decimal_val = 0
    for idx, val in enumerate(difference):
        if val:
            decimal_val |= 1 << idx

    return f"{decimal_val:016x}"


def compute_perceptual_hash(content: bytes, file_type: str = "") -> Optional[str]:
    """
    Compute perceptual hash from raw file bytes.
    Supports standard image formats (JPEG, PNG, WEBP, TIFF) and PDF documents.
    """
    try:
        if file_type == "application/pdf" or content.startswith(b"%PDF"):
            try:
                import fitz
                doc = fitz.open(stream=content, filetype="pdf")
                if len(doc) == 0:
                    return None
                page = doc[0]
                pix = page.get_pixmap(dpi=72)
                image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                return compute_dhash_from_image(image)
            except Exception as pe:
                logger.warning(f"Could not render PDF for pHash: {pe}")
                return None
        else:
            image = Image.open(io.BytesIO(content))
            return compute_dhash_from_image(image)
    except Exception as e:
        logger.warning(f"Failed to compute perceptual hash: {e}")
        return None


def hamming_distance(hash1: str, hash2: str) -> int:
    """
    Calculate the Hamming distance (number of differing bits) between two hex hashes.
    """
    try:
        val1 = int(hash1, 16)
        val2 = int(hash2, 16)
        xor_result = val1 ^ val2
        return bin(xor_result).count("1")
    except (ValueError, TypeError):
        return 64


async def find_duplicate_document(
    session: AsyncSession,
    user_id: uuid.UUID,
    perceptual_hash: Optional[str],
    current_doc_id: Optional[uuid.UUID] = None,
    different_type_from: Optional[str] = None,
) -> Optional[Tuple[Document, int]]:
    """
    Check if a student has already uploaded a document matching this perceptual hash.
    Returns (matching_document, hamming_distance) if duplicate found, else None.
    If different_type_from is specified, only matches documents with a different document_type.
    """
    if not perceptual_hash:
        return None

    statement = (
        select(Document)
        .where(Document.user_id == user_id)
        .where(Document.perceptual_hash.isnot(None))
    )
    if current_doc_id:
        statement = statement.where(Document.id != current_doc_id)
    if different_type_from:
        statement = statement.where(Document.document_type != different_type_from)

    result = await session.execute(statement)
    existing_docs = result.scalars().all()

    for doc in existing_docs:
        if doc.perceptual_hash:
            distance = hamming_distance(perceptual_hash, doc.perceptual_hash)
            if distance <= DUPLICATE_HAMMING_THRESHOLD:
                logger.info(
                    f"Duplicate detected: new hash {perceptual_hash} matches doc {doc.id} "
                    f"({doc.document_type}) with Hamming distance {distance}"
                )
                return (doc, distance)

    return None

