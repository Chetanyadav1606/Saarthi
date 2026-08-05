"""
Merge router — combines per-doc extraction JSONs into one profile.

Stateless endpoint: takes already-extracted per-doc results, returns unified
profile with source tracking and conflict flags. No database access needed.
"""

import logging
from fastapi import APIRouter, Depends

from app.middleware.auth import get_current_user
from app.models.user import User
from app.schemas.merge import MergeRequest, MergeResponse
from app.services.extraction.document_merge_service import document_merge_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/merge", tags=["Document Merge"])


@router.post("", response_model=MergeResponse)
async def merge_documents(
    body: MergeRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Merge multiple per-doc extraction results into one unified profile.

    Input: array of already-extracted documents (each with document_type + fields).
    Output: merged profile with source tracking + any field conflicts flagged.

    Conflicts are NEVER auto-resolved — any field with mismatched values
    across documents appears in the conflicts list for manual review.
    """
    docs = [doc.model_dump() for doc in body.documents]
    result = document_merge_service.merge(docs)
    return MergeResponse(**result)
