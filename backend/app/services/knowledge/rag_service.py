"""
RAG (Retrieval-Augmented Generation) service — NO Ollama dependency.

Orchestrates the full RAG pipeline entirely through the knowledge base:
1. Takes a student's question.
2. Retrieves relevant FAQ entries from ChromaDB vector store.
3. Constructs a context-enriched response from the knowledge base.
4. Returns the best matching answer with sources.

No LLM/Ollama involved — all responses are grounded in stored knowledge.
"""

from typing import List, Optional, Dict, Any, AsyncGenerator, Tuple

import uuid
import logging
import hashlib
import re
import time

from app.services.knowledge.vector_store import vector_store
from app.database import async_session
from app.models.document import Document
from app.models.user import User
from app.services.extraction.document_classifier import document_checklist

logger = logging.getLogger(__name__)


class RAGQueryCache:
    """In-memory TTL cache for RAG retrieval queries with SHA-256 keying."""

    def __init__(self, ttl: int = 3600):
        self.ttl = ttl
        self._cache: Dict[str, Tuple[Dict[str, Any], float]] = {}

    @staticmethod
    def normalize_question(question: str) -> str:
        q = question.lower().strip()
        # Strip trailing punctuation
        q = re.sub(r'[?!.,;:]+$', '', q).strip()
        # Collapse multiple whitespaces
        q = re.sub(r'\s+', ' ', q)
        return q

    def make_key(self, question: str, category: Optional[str] = None, n_context: int = 5) -> str:
        norm_q = self.normalize_question(question)
        norm_cat = (category or "").lower().strip()
        raw = f"q:{norm_q}|cat:{norm_cat}|n:{n_context}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        entry = self._cache.get(key)
        if not entry:
            return None
        data, expires_at = entry
        if time.monotonic() > expires_at:
            self._cache.pop(key, None)
            return None
        return data

    def set(self, key: str, data: Dict[str, Any]) -> None:
        self._cache[key] = (data, time.monotonic() + self.ttl)

    def clear(self) -> None:
        self._cache.clear()

# Fallback responses organized by topic for when ChromaDB has no results
FALLBACK_RESPONSES = {
    "admission": (
        "I can help you with engineering admission information.\n\n"
        "The admission process typically involves:\n"
        "1) CET or JEE Main entrance exam\n"
        "2) CAP (Centralized Admission Process) rounds\n"
        "3) Branch and college preference filling\n"
        "4) Seat allotment based on merit\n"
        "5) Document verification and fee payment\n\n"
        "For specific information about CET cutoffs, eligibility criteria, "
        "required documents, or counseling dates, please browse the Knowledge Base "
        "section or contact the admission helpdesk."
    ),
    "fee": (
        "Regarding fee structure:\n\n"
        "• Government/merit quota: approx ₹80,000 - ₹1,20,000 per year\n"
        "• Management quota: approx ₹1,50,000 - ₹2,50,000 per year\n"
        "• NRI quota: as per university norms\n\n"
        "Scholarships are available for eligible students (SC/ST/OBC/EWS). "
        "Fees can be paid online via UPI, Net Banking, or Card. "
        "Installment options are available.\n\n"
        "For exact fee amounts and payment deadlines, check the 'Tasks' section "
        "or contact the accounts office."
    ),
    "hostel": (
        "For hostel accommodation:\n\n"
        "• Hostel is not mandatory for day scholars (within 30 km radius)\n"
        "• Apply through the 'Hostel Application' section after admission\n"
        "• Room types: Triple (₹40k/yr), Double (₹55k/yr), Single (₹75k/yr)\n"
        "• Facilities: Wi-Fi, mess, 24/7 security, study rooms\n"
        "• Hostel allotment is first-come, first-served\n\n"
        "Required documents: Hostel application form, admission letter, Aadhaar, "
        "parent consent, medical certificate, anti-ragging affidavit."
    ),
    "academic": (
        "Academic information:\n\n"
        "• Semester system with internal assessment (40%) + end-semester exams (60%)\n"
        "• Minimum 75% attendance required per subject\n"
        "• CGPA-based grading on a 10-point scale\n"
        "• Minimum CGPA 4.0 required to graduate\n"
        "• Can carry up to 4 backlogs; more than 4 = year-back\n\n"
        "For the detailed academic calendar and course registration, visit the LMS portal."
    ),
    "lms": (
        "The LMS (Learning Management System):\n\n"
        "• Access course materials, assignments, grades, and attendance\n"
        "• Login with admission number and date of birth\n"
        "• Features: Discussion forums, notifications, timetable, exam schedule\n"
        "• Login issues: Contact IT helpdesk (computer center, Room B-201)\n\n"
        "You can access the LMS through the link provided during orientation."
    ),
    "exam": (
        "Exam information:\n\n"
        "• Internal assessments: 40% weightage (class tests, assignments, lab work)\n"
        "• End-semester exams: 60% weightage (3-hour written exam)\n"
        "• Need minimum 40% in both internal and external separately to pass\n"
        "• Failed a subject? Appear for supplementary exam in the next cycle\n"
        "• Check exam schedule on the LMS portal."
    ),
    "placement": (
        "Placement information:\n\n"
        "• Placement season runs from August to March of the final year\n"
        "• Minimum 60% CGPA (6.0) usually required, no active backlogs\n"
        "• Average package: ₹4-8 LPA depending on branch\n"
        "• Training starts from 3rd year: aptitude, coding, soft skills\n"
        "• Register on the placement portal with updated resume by July\n\n"
        "For current placement statistics, contact the placement office."
    ),
    "documents": (
        "Required documents for engineering admission:\n\n"
        "1) 10th and 12th Marksheets (originals + photocopies)\n"
        "2) Entrance exam scorecard (CET/JEE)\n"
        "3) Aadhaar Card and PAN Card\n"
        "4) Domicile Certificate\n"
        "5) Category Certificate (SC/ST/OBC/EWS) if applicable\n"
        "6) Non-Creamy Layer Certificate (for OBC)\n"
        "7) Transfer and Migration Certificates\n"
        "8) Passport-size photographs (6 copies)\n"
        "9) Gap Certificate (if applicable)\n"
        "10) Physical fitness certificate\n\n"
        "Upload scanned copies (PDF/JPG, max 500 KB) on the portal. "
        "Keep originals ready for physical verification during reporting."
    ),
    "general": (
        "Welcome to Saarthi! I'm your AI admission assistant. I can help you with:\n\n"
        "• Admission process and eligibility (CET/JEE, CAP rounds, merit lists)\n"
        "• Fee structure, payment methods, and scholarships\n"
        "• Hostel accommodation and facilities\n"
        "• Academic policies, grading, and attendance\n"
        "• Document requirements and verification\n"
        "• LMS portal access and troubleshooting\n"
        "• Exam schedule and rules\n"
        "• Placement preparation and process\n\n"
        "Just type your question and I'll do my best to help! "
        "For platform-specific issues, you can also raise a support ticket."
    ),
}

# =====================================================================


class RAGService:
    """Retrieval-Augmented Generation pipeline — no LLM dependency."""

    async def _fetch_document_context(self, user_id: str) -> Dict[str, Any]:
        """Fetch user's document upload status from the database."""
        try:
            uid = uuid.UUID(user_id)
        except (ValueError, TypeError):
            return {"uploaded_types": [], "missing": [], "completion_percentage": 0}

        async with async_session() as session:
            try:
                doc_result = await session.execute(
                    Document.__table__.select()
                    .where(Document.user_id == uid)
                    .where(Document.document_type.isnot(None))
                )
                rows = doc_result.fetchall()
                uploaded_types = list(set(r[8] for r in rows if r[8]))
                user_result = await session.execute(
                    User.__table__.select().where(User.id == uid)
                )
                _ = user_result.fetchone()
                category = "general"

                checklist_data = []
                if uploaded_types:
                    checklist_data = document_checklist.compute_checklist(
                        uploaded_types, category
                    )

                missing = [item["type"] for item in checklist_data if item["status"] == "missing"]
                pct = document_checklist.get_completion_percentage(uploaded_types, category)

                return {
                    "uploaded_types": uploaded_types,
                    "missing": missing,
                    "completion_percentage": pct,
                }
            except Exception as e:
                logger.warning(f"Failed to fetch document context: {e}")
                return {"uploaded_types": [], "missing": [], "completion_percentage": 0}

    def __init__(self):
        self.vector_store = vector_store
        self.cache = RAGQueryCache(ttl=3600)
        self.retrieval_failures_count: int = 0
        self.last_failure_reason: Optional[str] = None
        self.last_failure_timestamp: Optional[float] = None

    def invalidate_cache(self) -> None:
        """Clear RAG retrieval cache on knowledge mutations."""
        self.cache.clear()

    def get_rag_status(self) -> Dict[str, Any]:
        """Return operational metrics for RAG retrieval and caching."""
        return {
            "status": "degraded" if self.retrieval_failures_count > 0 else "healthy",
            "retrieval_failures_count": self.retrieval_failures_count,
            "last_failure_reason": self.last_failure_reason,
            "last_failure_timestamp": self.last_failure_timestamp,
            "cache_entries": len(self.cache._cache),
        }

    def reset_failure_stats(self) -> None:
        """Reset failure counter and reason (e.g. for testing or after reconnection)."""
        self.retrieval_failures_count = 0
        self.last_failure_reason = None
        self.last_failure_timestamp = None

    def _build_response_from_sources(
        self, question: str, sources: List[Dict], context_parts: List[str]
    ) -> str:
        """Build a response from retrieved knowledge base sources."""
        if not sources or not context_parts:
            return self._build_fallback_answer(question)

        q_lower = question.lower()

        if any(w in q_lower for w in ["hello", "hi ", "hey", "greetings"]):
            return (
                "Hello! I'm Saarthi, your AI admission assistant. "
                "How can I help you today? You can ask me about admissions, "
                "fees, documents, hostel, and more!"
            )

        if any(w in q_lower for w in ["thank", "thanks"]):
            return (
                "You're welcome! If you have any more questions, "
                "feel free to ask. I'm here to help!"
            )

        if any(w in q_lower for w in ["who are you", "what can you do", "help"]):
            return FALLBACK_RESPONSES["general"]

        best_answer = context_parts[0].split("A: ")[-1] if context_parts else ""

        if len(sources) > 1 and sources[1].get("relevance_score", 0) > 0.25:
            combined = best_answer
            for i in range(1, min(3, len(sources))):
                additional = (
                    context_parts[i].split("A: ")[-1]
                    if i < len(context_parts)
                    else ""
                )
                if additional and additional != best_answer:
                    combined += "\n\n" + additional
            return combined

        return best_answer

    def _build_fallback_answer(
        self, question: str, category: Optional[str] = None
    ) -> str:
        """Build a context-based fallback answer without retrieval."""
        q_lower = question.lower()

        if any(w in q_lower for w in ["hello", "hi ", "hey", "greetings"]):
            return (
                "Hello! I'm Saarthi, your AI admission assistant. "
                "How can I help you today? You can ask me about admissions, "
                "fees, documents, hostel, and more!"
            )

        if any(w in q_lower for w in ["thank", "thanks"]):
            return (
                "You're welcome! If you have any more questions, "
                "feel free to ask. I'm here to help!"
            )

        if any(w in q_lower for w in ["who are you", "what can you do", "help"]):
            return FALLBACK_RESPONSES["general"]

        if any(
            w in q_lower
            for w in ["admission", "cet", "jee", "cap", "cutoff", "merit", "apply", "seat"]
        ):
            return FALLBACK_RESPONSES["admission"]

        if any(
            w in q_lower
            for w in ["fee", "payment", "scholarship", "installment", "reimbursement", "pay"]
        ):
            return FALLBACK_RESPONSES["fee"]

        if any(
            w in q_lower
            for w in ["hostel", "accommodation", "room", "mess", "dorm"]
        ):
            return FALLBACK_RESPONSES["hostel"]

        if any(
            w in q_lower
            for w in ["document", "certificate", "upload", "scanned", "marksheet"]
        ):
            return FALLBACK_RESPONSES["documents"]

        if any(
            w in q_lower
            for w in ["academic", "syllabus", "attendance", "grade", "cgpa", "semester"]
        ):
            return FALLBACK_RESPONSES["academic"]

        if any(w in q_lower for w in ["lms", "login", "password", "portal"]):
            return FALLBACK_RESPONSES["lms"]

        if any(
            w in q_lower for w in ["exam", "test", "fail", "backlog", "supplementary"]
        ):
            return FALLBACK_RESPONSES["exam"]

        if any(
            w in q_lower for w in ["placement", "job", "company", "interview", "package"]
        ):
            return FALLBACK_RESPONSES["placement"]

        if category and category.lower() in FALLBACK_RESPONSES:
            return FALLBACK_RESPONSES[category.lower()]

        return FALLBACK_RESPONSES["general"]

    async def query(
        self,
        question: str,
        category: Optional[str] = None,
        n_context: int = 5,
        user_id: Optional[str] = None,
        uploaded_docs: Optional[List[Dict]] = None,
        missing_docs: Optional[List[str]] = None,
        doc_completion_pct: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Full RAG pipeline: retrieve from vector store -> build response.
        Optionally injects document context when user_id is provided.
        """
        sources = []
        context_parts = []

        # Auto-fetch document context if user_id is provided and context not given
        if user_id and uploaded_docs is None and missing_docs is None:
            doc_ctx = await self._fetch_document_context(user_id)
            uploaded_docs = doc_ctx.get("uploaded_types", [])
            missing_docs = doc_ctx.get("missing", [])
            doc_completion_pct = doc_ctx.get("completion_percentage", 0)

        # Build document-aware context prefix
        doc_context = ""
        if uploaded_docs is not None and missing_docs is not None:
            if uploaded_docs:
                doc_list = "\n".join(f"  ✅ {d}" for d in uploaded_docs)
                doc_context += f"\n\nUploaded documents:\n{doc_list}"
            if missing_docs:
                missing_list = "\n".join(f"  ❌ {d}" for d in missing_docs)
                doc_context += f"\n\nMissing documents:\n{missing_list}"
            if doc_completion_pct is not None:
                doc_context += f"\n\nDocument completion: {doc_completion_pct}%"

        # Check cache for core retrieval result (bypassing doc-context)
        cache_key = self.cache.make_key(question, category, n_context)
        cached_result = self.cache.get(cache_key)
        if cached_result is not None:
            ans = cached_result["answer"]
            if doc_context:
                ans = ans + doc_context
            return {
                "answer": ans,
                "sources": cached_result["sources"],
                "context_used": cached_result["context_used"],
                "fallback": cached_result.get("fallback", False),
            }

        last_retrieval_error = None
        try:
            results = await self.vector_store.query(
                query_text=question,
                n_results=n_context,
                category_filter=category,
            )

            if results and results.get("documents"):
                for i, (doc, metadata, distance) in enumerate(
                    zip(
                        results["documents"][0],
                        results["metadatas"][0],
                        results["distances"][0],
                    )
                ):
                    context_parts.append(
                        f"[Source {i + 1}] (Category: {metadata.get('category', 'N/A')})\n"
                        f"Q: {metadata.get('question', 'N/A')}\n"
                        f"A: {doc}"
                    )
                    sources.append({
                        "question": metadata.get("question", ""),
                        "category": metadata.get("category", ""),
                        "relevance_score": round(1 - distance, 3) if distance else 0,
                    })
        except Exception as exc:
            self.retrieval_failures_count += 1
            self.last_failure_reason = str(exc)
            self.last_failure_timestamp = time.time()
            logger.warning("RAG retrieval failed: %s", exc, exc_info=True)
            last_retrieval_error = str(exc)

        if sources:
            base_answer = self._build_response_from_sources(question, sources, context_parts)
            self.cache.set(cache_key, {
                "answer": base_answer,
                "sources": sources,
                "context_used": len(sources),
                "fallback": False,
            })
            answer = base_answer + doc_context if doc_context else base_answer
            return {
                "answer": answer,
                "sources": sources,
                "context_used": len(sources),
            }

        base_answer = self._build_fallback_answer(question, category)
        cache_data = {
            "answer": base_answer,
            "sources": [],
            "context_used": 0,
            "fallback": True,
        }
        if not last_retrieval_error:
            self.cache.set(cache_key, cache_data)

        answer = base_answer + doc_context if doc_context else base_answer
        response_dict: Dict[str, Any] = {
            "answer": answer,
            "sources": [],
            "context_used": 0,
            "fallback": True,
        }
        if last_retrieval_error:
            response_dict["retrieval_error"] = last_retrieval_error
        return response_dict

    async def query_stream(
        self,
        question: str,
        category: Optional[str] = None,
        n_context: int = 5,
    ) -> AsyncGenerator[str, None]:
        """Streaming variant — yields the full answer in a single chunk."""
        result = await self.query(
            question=question,
            category=category,
            n_context=n_context,
        )
        yield result.get("answer", "I couldn't process your request.")

    async def search_knowledge_base(
        self,
        query: str,
        category: Optional[str] = None,
        n_results: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search the knowledge base without generating a response."""
        results = await self.vector_store.query(
            query_text=query,
            n_results=n_results,
            category_filter=category,
        )

        entries = []
        if results and results.get("documents"):
            for doc, metadata, distance, doc_id in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
                results["ids"][0],
            ):
                entries.append({
                    "id": doc_id,
                    "question": metadata.get("question", ""),
                    "answer": doc,
                    "category": metadata.get("category", ""),
                    "relevance_score": round(1 - distance, 3) if distance else 0,
                })

        return entries


# Singleton instance
rag_service = RAGService()
