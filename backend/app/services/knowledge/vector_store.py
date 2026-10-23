"""
Vector Store service — manages ChromaDB for FAQ/Knowledge Base storage and retrieval.
Handles collection management, document ingestion, and similarity search.
All public methods are async to avoid blocking the event loop.
Uses Ollama embeddings via nomic-embed-text for semantic search.
"""

import asyncio
import logging
import threading
import time
from typing import List, Optional, Dict, Any
from concurrent.futures import ThreadPoolExecutor

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Thread pool for blocking ChromaDB calls
_chroma_executor = ThreadPoolExecutor(max_workers=4)


class VectorStoreService:
    """Manages ChromaDB collections for the RAG knowledge base."""

    COLLECTION_NAME = "saarthi_knowledge_base"

    def __init__(self):
        self._client: Optional[chromadb.ClientAPI] = None
        self._collection = None
        self._collection_lock = threading.Lock()
        self._embedding_fn = None
        self._embedding_fn_initialized = False
        self._probe_lock = threading.Lock()
        self._ollama_probe_cached: Optional[bool] = None
        self._ollama_probe_timestamp: float = 0.0

    def _ensure_embedding_fn(self):
        """Initialize the embedding function lazily on first use.

        Thread-safe. Does not run during module import or application boot.
        Uses a short timeout probe (default 1.5s) to avoid stalling when Ollama is stopped,
        and logs a single clean warning on failure before falling back.
        """
        if self._embedding_fn_initialized:
            return self._embedding_fn
        with self._probe_lock:
            if self._embedding_fn_initialized:
                return self._embedding_fn

            fallback_msg = "Falling back to DefaultEmbeddingFunction (HuggingFace all-MiniLM-L6-v2)"
            emb_model = settings.EMBEDDING_MODEL_NAME
            probe_timeout = getattr(settings, "OLLAMA_PROBE_TIMEOUT", 1.5)

            ollama_ok = False
            try:
                import httpx
                resp = httpx.get(
                    f"{settings.OLLAMA_BASE_URL}/api/tags",
                    timeout=probe_timeout,
                )
                if resp.status_code == 200:
                    models = [m.get("name", "") for m in resp.json().get("models", [])]
                    if any(emb_model in m for m in models):
                        ollama_ok = True
                    else:
                        logger.warning(
                            "Ollama model '%s' not found (have: %s). %s",
                            emb_model, models, fallback_msg,
                        )
                else:
                    logger.warning("Ollama /api/tags returned HTTP %s. %s", resp.status_code, fallback_msg)
            except Exception as e:
                logger.warning(
                    "Ollama model probe failed for '%s' (%s). %s",
                    emb_model, e, fallback_msg,
                )

            if ollama_ok:
                try:
                    from chromadb.utils.embedding_functions import OllamaEmbeddingFunction
                    self._embedding_fn = OllamaEmbeddingFunction(
                        model_name=emb_model,
                        url=f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                    )
                    logger.info("Using OllamaEmbeddingFunction with model '%s'", emb_model)
                except Exception as ef_err:
                    logger.warning("OllamaEmbeddingFunction creation failed (%s). %s", ef_err, fallback_msg)
                    ollama_ok = False

            if not ollama_ok:
                try:
                    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
                    self._embedding_fn = DefaultEmbeddingFunction()
                    logger.info("Using DefaultEmbeddingFunction (HuggingFace all-MiniLM-L6-v2)")
                except Exception as e2:
                    logger.warning("DefaultEmbeddingFunction also failed (%s), using no-op embedding", e2)
                    self._embedding_fn = None

            self._embedding_fn_initialized = True
            return self._embedding_fn

    def _init_embedding_fn(self):
        """Backward-compatible alias for _ensure_embedding_fn."""
        return self._ensure_embedding_fn()

    @property
    def embedding_fn(self):
        """Return the embedding function, lazily initializing if not done."""
        return self._ensure_embedding_fn()

    async def check_ollama_available(self, timeout: Optional[float] = None) -> bool:
        """Async, cached check for Ollama availability. Cache valid for 30 seconds."""
        now = time.monotonic()
        if self._ollama_probe_cached is not None and (now - self._ollama_probe_timestamp) < 30.0:
            return self._ollama_probe_cached

        t = timeout if timeout is not None else getattr(settings, "OLLAMA_PROBE_TIMEOUT", 1.5)
        try:
            import httpx
            async with httpx.AsyncClient(timeout=t) as client:
                r = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
                available = r.status_code == 200
        except Exception:
            available = False

        self._ollama_probe_cached = available
        self._ollama_probe_timestamp = now
        return available

    @property
    def client(self) -> chromadb.ClientAPI:
        """Lazy-initialize the ChromaDB persistent client."""
        if self._client is None:
            self._client = chromadb.PersistentClient(
                path=settings.CHROMA_PERSIST_DIR,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        return self._client

    @property
    def collection(self) -> chromadb.Collection:
        """Get or create the main knowledge base collection with Ollama embeddings.
        Caches the collection handle to avoid get_or_create_collection overhead on every call.
        """
        if self._collection is not None:
            return self._collection

        with self._collection_lock:
            if self._collection is not None:
                return self._collection

            kwargs = {
                "name": self.COLLECTION_NAME,
                "metadata": {"description": "Saarthi student onboarding knowledge base"},
            }
            fn = self.embedding_fn
            if fn is not None:
                kwargs["embedding_function"] = fn
            self._collection = self.client.get_or_create_collection(**kwargs)
            return self._collection

    async def add_documents(
        self,
        documents: List[str],
        metadatas: List[Dict[str, Any]],
        ids: List[str],
    ) -> bool:
        kwargs = {
            "documents": documents,
            "metadatas": metadatas,
            "ids": ids,
        }
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(
                _chroma_executor, lambda: self.collection.add(**kwargs)
            )
            return True
        except Exception as e:
            logger.warning(f"ChromaDB add_documents failed: {e}")
            return False

    async def query(
        self,
        query_text: Optional[str] = None,
        query_embedding: Optional[List[float]] = None,
        n_results: int = 5,
        category_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        where_filter = None
        if category_filter:
            where_filter = {"category": category_filter}

        kwargs = {
            "n_results": n_results,
        }

        if query_embedding:
            kwargs["query_embeddings"] = [query_embedding]
        elif query_text:
            kwargs["query_texts"] = [query_text]
        else:
            raise ValueError("Either query_text or query_embedding must be provided")

        if where_filter:
            kwargs["where"] = where_filter

        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(
            _chroma_executor, lambda: self.collection.query(**kwargs)
        )
        return results

    async def delete_by_id(self, doc_id: str) -> None:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            _chroma_executor, lambda: self.collection.delete(ids=[doc_id])
        )

    async def delete_by_ids(self, doc_ids: List[str]) -> None:
        if doc_ids:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                _chroma_executor, lambda: self.collection.delete(ids=doc_ids)
            )

    async def update_document(
        self,
        doc_id: str,
        document: str,
        metadata: Dict[str, Any],
    ) -> None:
        kwargs = {
            "ids": [doc_id],
            "documents": [document],
            "metadatas": [metadata],
        }
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            _chroma_executor, lambda: self.collection.update(**kwargs)
        )

    def get_collection_stats(self) -> Dict[str, Any]:
        try:
            count = self.collection.count()
            return {
                "collection_name": self.COLLECTION_NAME,
                "document_count": count,
                "embedding_model": settings.EMBEDDING_MODEL_NAME,
                "embedding_fn": type(self._embedding_fn).__name__ if self._embedding_fn else "none",
                "status": "healthy",
            }
        except Exception as e:
            return {
                "collection_name": self.COLLECTION_NAME,
                "status": "error",
                "message": str(e),
                "error": True,
            }

    async def reset_collection(self) -> None:
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                _chroma_executor,
                lambda: self.client.delete_collection(self.COLLECTION_NAME),
            )
        except Exception:
            pass
        with self._collection_lock:
            self._collection = None
        _ = self.collection


# Singleton instance
vector_store = VectorStoreService()
