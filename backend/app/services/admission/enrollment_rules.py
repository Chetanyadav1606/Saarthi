"""Document gate shared by admin approval and enrollment (W7-02, A-23).

Both ``POST /admin/applications/{id}/approve`` and payment-time enrollment must
apply the same rule, so it lives in one place:

* the student has uploaded at least one document, and
* **every** uploaded document is ``VERIFIED`` (only the admin verify endpoint
  sets that status, hard rule 2).

Previously enrollment checked only that *one* verified document existed
(``LIMIT 1``), so a single verified photo plus unverified marksheets could
enroll a student.

"Required" here means every document the student has uploaded, not the
``REQUIRED_DOCUMENTS`` catalogue: that catalogue includes items that only exist
after payment (``fee_receipt``), so it cannot gate enrollment.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentStatus


@dataclass(frozen=True)
class DocumentGate:
    ok: bool
    total: int
    unverified_names: tuple[str, ...]

    @property
    def reason(self) -> str | None:
        if self.ok:
            return None
        if self.total == 0:
            return "No documents uploaded"
        return f"Documents not verified ({', '.join(self.unverified_names)})"


async def document_gate(session: AsyncSession, user_id: uuid.UUID, *, sample: int = 3) -> DocumentGate:
    """Return whether the student's documents allow approval/enrollment.

    Two bounded queries: a count, then up to ``sample`` unverified names for the
    error message.
    """
    total = (
        await session.execute(select(func.count(Document.id)).where(Document.user_id == user_id))
    ).scalar_one()
    if total == 0:
        return DocumentGate(ok=False, total=0, unverified_names=())

    rows = (
        await session.execute(
            select(Document.document_type, Document.original_filename)
            .where(Document.user_id == user_id, Document.status != DocumentStatus.VERIFIED)
            .order_by(Document.created_at)
            .limit(sample)
        )
    ).all()
    names = tuple((doc_type or filename or "document") for doc_type, filename in rows)
    return DocumentGate(ok=not names, total=total, unverified_names=names)
