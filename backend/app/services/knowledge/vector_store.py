"""
Vector Store service — manages ChromaDB for FAQ/Knowledge Base storage and retrieval.
Handles collection management, document ingestion, and similarity search.
All public methods are async to avoid blocking the event loop.
Uses Ollama embeddings via nomic-embed-text for semantic search.
"""

import asyncio
import logging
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
        self._embedding_fn = None
        self._init_embedding_fn()

    def _init_embedding_fn(self):
        """Initialize the embedding function — Ollama via ChromaDB or fallback."""
        fallback_msg = "Falling back to DefaultEmbeddingFunction (HuggingFace all-MiniLM-L6-v2)"
        try:
            from chromadb.utils.embedding_functions import OllamaEmbeddingFunction
            import httpx
            # Quick check if the embedding model exists in Ollama
            try:
                resp = httpx.get(
                    f"{settings.OLLAMA_BASE_URL}/api/tags",
                    timeout=5,
                )
                if resp.status_code == 200:
                    models = [m["name"] for m in resp.json().get("models", [])]
                    emb_model = settings.EMBEDDING_MODEL_NAME
                    if not any(emb_model in m for m in models):
                        logger.warning(
                            f"Ollama model '{emb_model}' not found (have: {models}). {fallback_msg}"
                        )
                        raise RuntimeError(f"Model {emb_model} not available")
            except Exception as check_err:
                logger.warning(f"Ollama model check failed ({check_err}). {fallback_msg}")
                raise
            self._embedding_fn = OllamaEmbeddingFunction(
                model_name=settings.EMBEDDING_MODEL_NAME,
                url=f"{settings.OLLAMA_BASE_URL}/api/embeddings",
            )
            logger.info(f"Using OllamaEmbeddingFunction with model '{settings.EMBEDDING_MODEL_NAME}'")
        except Exception as e:
            logger.warning(f"Ollama embedding unavailable ({e}). {fallback_msg}")
            try:
                from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
                self._embedding_fn = DefaultEmbeddingFunction()
                logger.info("Using DefaultEmbeddingFunction (HuggingFace all-MiniLM-L6-v2)")
            except Exception as e2:
                logger.warning(f"DefaultEmbeddingFunction also failed ({e2}), using no-op embedding")
                self._embedding_fn = None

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
        """Get or create the main knowledge base collection with Ollama embeddings."""
        kwargs = {
            "name": self.COLLECTION_NAME,
            "metadata": {"description": "Saarthi student onboarding knowledge base"},
        }
        if self._embedding_fn is not None:
            kwargs["embedding_function"] = self._embedding_fn
        return self.client.get_or_create_collection(**kwargs)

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
        _ = self.collection


# Singleton instance
vector_store = VectorStoreService()
