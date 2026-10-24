"""
Knowledge Base management service — handles ingestion, updates, and deletion
of FAQ entries into both PostgreSQL (metadata) and ChromaDB (vectors).
"""

import uuid
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeEntry, KnowledgeCategory
from app.services.knowledge.vector_store import vector_store
from app.services.knowledge.rag_service import rag_service
from app.data.default_faqs import DEFAULT_FAQS
from app.data.admission_knowledge import ADMISSION_KNOWLEDGE_BASE

logger = logging.getLogger(__name__)


class KnowledgeService:
    """Manages the dual-store knowledge base (PostgreSQL + ChromaDB)."""

    def __init__(self):
        self.vector_store = vector_store

    async def ingest_single_entry(
        self,
        session: AsyncSession,
        question: str,
        answer: str,
        category: str,
        source: str = "manual",
        created_by: Optional[uuid.UUID] = None,
    ) -> KnowledgeEntry:
        """
        Ingest a single FAQ entry into both PostgreSQL and ChromaDB.
        """
        chroma_id = str(uuid.uuid4())

        # 1. Add to ChromaDB (non-critical — PostgreSQL is the primary store)
        chroma_ok = False
        try:
            chroma_ok = await self.vector_store.add_documents(
                documents=[answer],
                metadatas=[{
                    "question": question,
                    "category": category,
                    "source": source,
                }],
                ids=[chroma_id],
            )
        except Exception as e:
            logger.warning(f"ChromaDB ingestion skipped for '{question[:50]}...': {e}")

        # 2. Create PostgreSQL record (always, even if ChromaDB failed)
        entry = KnowledgeEntry(
            question=question,
            answer=answer,
            category=KnowledgeCategory(category),
            source=source,
            chroma_id=chroma_id if chroma_ok else None,
            created_by=created_by,
        )
        session.add(entry)
        await session.flush()
        rag_service.invalidate_cache()

        return entry

    async def ingest_default_faqs(self, session: AsyncSession, chunk_size: int = 50) -> int:
        """
        Ingest all default FAQs AND admission knowledge base into the vector store.
        Batches database lookups into a single SELECT for existing questions,
        batches ChromaDB embeddings into chunked additions, and performs bulk
        SQL insert.
        Returns the number of new entries ingested.
        """
        all_entries = DEFAULT_FAQS + ADMISSION_KNOWLEDGE_BASE

        # 1. Fetch all existing question texts in a single SELECT query
        existing_result = await session.execute(select(KnowledgeEntry.question))
        existing_questions = set(existing_result.scalars().all())

        # 2. Filter down to entries that don't already exist
        new_faqs = [faq for faq in all_entries if faq["question"] not in existing_questions]
        if not new_faqs:
            return 0

        # Deduplicate within the default set itself if any questions repeat
        seen_in_batch = set()
        unique_new_faqs = []
        for faq in new_faqs:
            q = faq["question"]
            if q not in seen_in_batch:
                seen_in_batch.add(q)
                unique_new_faqs.append(faq)

        chroma_ids = [str(uuid.uuid4()) for _ in unique_new_faqs]
        documents = [faq["answer"] for faq in unique_new_faqs]
        metadatas = [
            {
                "question": faq["question"],
                "category": faq["category"],
                "source": "default_seed",
            }
            for faq in unique_new_faqs
        ]

        # 3. Add to ChromaDB in chunks (chunk_size=50 means 75 items -> 2 embed calls)
        chroma_success_ids = set()
        for i in range(0, len(unique_new_faqs), chunk_size):
            chunk_docs = documents[i : i + chunk_size]
            chunk_metas = metadatas[i : i + chunk_size]
            chunk_ids = chroma_ids[i : i + chunk_size]
            try:
                ok = await self.vector_store.add_documents(
                    documents=chunk_docs,
                    metadatas=chunk_metas,
                    ids=chunk_ids,
                )
                if ok:
                    chroma_success_ids.update(chunk_ids)
                else:
                    logger.warning("ChromaDB chunk ingestion returned False")
            except Exception as e:
                logger.warning(f"ChromaDB batch ingestion chunk failed: {e}")

        # 4. Bulk insert into PostgreSQL
        entries = [
            KnowledgeEntry(
                question=faq["question"],
                answer=faq["answer"],
                category=KnowledgeCategory(faq["category"]),
                source="default_seed",
                chroma_id=cid if cid in chroma_success_ids else None,
                created_by=None,
            )
            for faq, cid in zip(unique_new_faqs, chroma_ids)
        ]
        session.add_all(entries)
        await session.flush()
        rag_service.invalidate_cache()

        return len(entries)

    async def re_embed_existing(self, session: AsyncSession, chunk_size: int = 50) -> int:
        """
        Re-embed knowledge entries that have a NULL chroma_id.
        Batches ChromaDB additions in chunks.
        """
        result = await session.execute(
            select(KnowledgeEntry).where(KnowledgeEntry.chroma_id.is_(None))
        )
        entries = result.scalars().all()
        if not entries:
            return 0

        count = 0
        for i in range(0, len(entries), chunk_size):
            chunk = entries[i : i + chunk_size]
            chunk_ids = [str(uuid.uuid4()) for _ in chunk]
            chunk_docs = [e.answer for e in chunk]
            chunk_metas = [
                {
                    "question": e.question,
                    "category": e.category.value if hasattr(e.category, "value") else str(e.category),
                    "source": e.source or "re_embed",
                }
                for e in chunk
            ]
            try:
                ok = await self.vector_store.add_documents(
                    documents=chunk_docs,
                    metadatas=chunk_metas,
                    ids=chunk_ids,
                )
                if ok:
                    for entry, cid in zip(chunk, chunk_ids):
                        entry.chroma_id = cid
                        session.add(entry)
                    count += len(chunk)
                else:
                    logger.warning(f"Re-embed failed for chunk of {len(chunk)} entries")
            except Exception as e:
                logger.warning(f"Re-embed error for chunk: {e}")

        if count:
            await session.flush()
            rag_service.invalidate_cache()
        return count

    async def get_all_entries(
        self,
        session: AsyncSession,
        category: Optional[str] = None,
        active_only: bool = True,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[KnowledgeEntry]:
        """Get all knowledge base entries from PostgreSQL."""
        statement = select(KnowledgeEntry)

        if category:
            statement = statement.where(
                KnowledgeEntry.category == KnowledgeCategory(category)
            )
        if active_only:
            statement = statement.where(KnowledgeEntry.is_active.is_(True))

        statement = statement.order_by(KnowledgeEntry.category, KnowledgeEntry.created_at)
        if offset is not None:
            statement = statement.offset(offset)
        if limit is not None:
            statement = statement.limit(limit)
        result = await session.execute(statement)
        return result.scalars().all()

    async def get_entry_by_id(
        self, session: AsyncSession, entry_id: uuid.UUID
    ) -> Optional[KnowledgeEntry]:
        """Get a single knowledge entry by ID."""
        statement = select(KnowledgeEntry).where(KnowledgeEntry.id == entry_id)
        result = await session.execute(statement)
        return result.scalar_one_or_none()

    async def update_entry(
        self,
        session: AsyncSession,
        entry_id: uuid.UUID,
        question: Optional[str] = None,
        answer: Optional[str] = None,
        category: Optional[str] = None,
    ) -> Optional[KnowledgeEntry]:
        """
        Update a knowledge entry in both PostgreSQL and ChromaDB.
        """
        entry = await self.get_entry_by_id(session, entry_id)
        if not entry:
            return None

        # Update fields
        if question is not None:
            entry.question = question
        if answer is not None:
            entry.answer = answer
        if category is not None:
            entry.category = KnowledgeCategory(category)

        entry.updated_at = datetime.utcnow()
        session.add(entry)

        # Update in ChromaDB
        if entry.chroma_id:
            await self.vector_store.update_document(
                doc_id=entry.chroma_id,
                document=entry.answer,
                metadata={
                    "question": entry.question,
                    "category": entry.category.value,
                    "source": entry.source,
                },
            )

        await session.flush()
        rag_service.invalidate_cache()
        return entry

    async def delete_entry(
        self, session: AsyncSession, entry_id: uuid.UUID
    ) -> bool:
        """Delete a knowledge entry from both PostgreSQL and ChromaDB."""
        entry = await self.get_entry_by_id(session, entry_id)
        if not entry:
            return False

        # Remove from ChromaDB
        if entry.chroma_id:
            try:
                await self.vector_store.delete_by_id(entry.chroma_id)
            except Exception:
                pass  # ChromaDB entry might already be gone

        # Remove from PostgreSQL
        await session.delete(entry)
        rag_service.invalidate_cache()
        return True

    async def toggle_active(
        self, session: AsyncSession, entry_id: uuid.UUID
    ) -> Optional[KnowledgeEntry]:
        """Toggle the active/inactive status of a knowledge entry."""
        entry = await self.get_entry_by_id(session, entry_id)
        if not entry:
            return None

        entry.is_active = not entry.is_active
        entry.updated_at = datetime.utcnow()
        session.add(entry)
        await session.flush()
        rag_service.invalidate_cache()
        return entry

    async def get_vector_store_stats(self) -> Dict[str, Any]:
        """Get ChromaDB collection statistics."""
        return self.vector_store.get_collection_stats()


# Singleton instance
knowledge_service = KnowledgeService()
