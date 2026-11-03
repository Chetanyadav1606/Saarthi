"""
Ollama service — stripped to only health check and embeddings.
No conversational/generate methods. RAG pipeline handles all responses.
"""

import asyncio
import logging
import httpx
from typing import List
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class OllamaService:
    """Handles Ollama communication for health checks and embeddings only."""

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.vision_model = settings.OLLAMA_VISION_MODEL

    async def check_health(self, timeout: float = 10.0) -> dict:
        """Check if Ollama is running and the required model is available."""
        try:
            async with httpx.AsyncClient(timeout=max(0.1, timeout)) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code != 200:
                    return {"status": "error", "message": "Ollama not reachable"}
                models = response.json().get("models", [])
                model_names = [m["name"] for m in models]
                return {
                    "status": "connected",
                    "available_models": model_names,
                    "text_model": self.model,
                    "text_model_available": any(
                        self.model in name for name in model_names
                    ),
                    "vision_model": self.vision_model,
                    "vision_model_available": any(
                        self.vision_model in name for name in model_names
                    ),
                }
        except httpx.TimeoutException:
            return {
                "status": "timeout",
                "message": f"Ollama health check exceeded {timeout:.1f}s",
                "error": True,
            }
        except httpx.ConnectError:
            return {
                "status": "disconnected",
                "message": "Cannot connect to Ollama. Is it running?",
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def generate_embeddings(
        self, texts: List[str], model: str = "nomic-embed-text"
    ) -> List[List[float]]:
        """Generate embeddings for a list of texts using Ollama in a single batched HTTP request."""
        if not texts:
            return []

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/api/embed",
                json={"model": model, "input": texts},
            )
            response.raise_for_status()
            data = response.json()
            return data.get("embeddings", [])

    async def generate_single_embedding(
        self, text: str, model: str = "nomic-embed-text"
    ) -> List[float]:
        """Generate embedding for a single text."""
        result = await self.generate_embeddings([text], model=model)
        return result[0] if result else []


# Singleton instance
ollama_service = OllamaService()


async def warm_embedding_model(
    max_retries: int = 3,
    initial_delay: float = 0.5,
    backoff: float = 2.0,
) -> bool:
    """
    Non-blocking background probe to warm up the embedding model in Ollama.
    Retries with exponential backoff if Ollama is booting or slow.
    """
    delay = initial_delay
    model_name = getattr(settings, "EMBEDDING_MODEL_NAME", "nomic-embed-text")
    for attempt in range(1, max_retries + 1):
        try:
            health = await ollama_service.check_health(timeout=2.0)
            if health.get("status") == "connected":
                emb = await ollama_service.generate_single_embedding("warmup probe", model=model_name)
                if emb:
                    logger.info("Embedding model '%s' warmed successfully on attempt %d", model_name, attempt)
                    return True
        except Exception as e:
            logger.debug("Warmup attempt %d failed: %s", attempt, e)

        if attempt < max_retries:
            await asyncio.sleep(delay)
            delay *= backoff

    logger.info("Embedding model '%s' warmup completed (model will warm on first query)", model_name)
    return False
