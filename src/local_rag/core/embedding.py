"""Embedding manager with provider fallback and dimension detection.

Ported from ClawRag/backend/src/core/embedding_manager.py patterns,
simplified for direct use (no LlamaIndex dependency for embeddings).
"""

import httpx
from loguru import logger

from local_rag.config import EmbeddingProvider, Settings

KNOWN_DIMENSIONS: dict[str, int] = {
    "nomic-embed-text:latest": 768,
    "nomic-embed-text": 768,
    "mxbai-embed-large": 1024,
    "mxbai-embed-large:latest": 1024,
    "all-minilm:l6-v2": 384,
    "all-minilm": 384,
    "all-minilm:latest": 384,
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
    "sentence-transformers/all-MiniLM-L6-v2": 384,
    "gemini-embedding-001": 3072,
    "text-embedding-005": 768,
}

FALLBACK_CHAINS: dict[str, list[str]] = {
    "ollama": ["nomic-embed-text", "all-minilm", "all-minilm:l6-v2"],
    "openai": ["text-embedding-3-small", "text-embedding-ada-002"],
    "openai_compatible": ["text-embedding-3-small"],
    "gemini": ["gemini-embedding-001", "text-embedding-005"],
}

_TIMEOUT = 60.0


class EmbeddingManager:
    """Generate embeddings via Ollama or OpenAI-compatible APIs."""

    def __init__(self, settings: Settings | None = None):
        from local_rag.config import get_settings

        self._settings = settings or get_settings()
        self._provider = self._settings.embedding_provider
        self._model = self._settings.embedding_model
        self._dimensions: int | None = KNOWN_DIMENSIONS.get(self._model)
        self._validated = False

    @property
    def provider(self) -> str:
        return self._provider.value

    @property
    def model(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int | None:
        return self._dimensions

    async def validate(self) -> bool:
        """Validate connection and detect embedding dimensions."""
        try:
            result = await self.generate_embeddings(["test"])
            if result and result[0]:
                self._dimensions = len(result[0])
                self._validated = True
                logger.info(
                    f"Embedding provider validated: {self._provider.value}/"
                    f"{self._model} ({self._dimensions}d)"
                )
                return True
        except Exception as exc:
            logger.warning(
                f"Primary embedding model failed: {exc}. Trying fallbacks..."
            )
            return await self._try_fallbacks()
        return False

    async def _try_fallbacks(self) -> bool:
        chain = FALLBACK_CHAINS.get(self._provider.value, [])
        for fallback_model in chain:
            if fallback_model == self._model:
                continue
            logger.info(f"Trying fallback model: {fallback_model}")
            original = self._model
            self._model = fallback_model
            try:
                result = await self.generate_embeddings(["test"])
                if result and result[0]:
                    self._dimensions = len(result[0])
                    self._validated = True
                    logger.info(
                        f"Fallback succeeded: {fallback_model} ({self._dimensions}d)"
                    )
                    return True
            except Exception:
                self._model = original
        logger.error("All embedding models failed validation")
        return False

    async def generate_embeddings(
        self, texts: list[str]
    ) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        if self._provider == EmbeddingProvider.OLLAMA:
            return await self._ollama_embed(texts)
        elif self._provider in (
            EmbeddingProvider.OPENAI,
            EmbeddingProvider.OPENAI_COMPATIBLE,
        ):
            return await self._openai_embed(texts)
        elif self._provider == EmbeddingProvider.GEMINI:
            return await self._gemini_embed(texts)
        raise ValueError(f"Unsupported provider: {self._provider}")

    async def _ollama_embed(self, texts: list[str]) -> list[list[float]]:
        base = self._settings.ollama_host.rstrip("/")
        url = f"{base}/api/embed"
        embeddings: list[list[float]] = []

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            for text in texts:
                resp = await client.post(
                    url, json={"model": self._model, "input": text}
                )
                resp.raise_for_status()
                data = resp.json()
                if "embeddings" in data and data["embeddings"]:
                    embeddings.append(data["embeddings"][0])
                elif "embedding" in data:
                    embeddings.append(data["embedding"])
                else:
                    raise ValueError(
                        f"Unexpected Ollama response format: {list(data.keys())}"
                    )
        return embeddings

    async def _openai_embed(self, texts: list[str]) -> list[list[float]]:
        if self._provider == EmbeddingProvider.OPENAI_COMPATIBLE:
            base = self._settings.openai_base_url.rstrip("/")
        else:
            base = "https://api.openai.com/v1"

        url = f"{base}/embeddings"
        headers = {}
        if self._settings.openai_api_key:
            headers["Authorization"] = f"Bearer {self._settings.openai_api_key}"

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                url,
                json={"model": self._model, "input": texts},
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
            return [item["embedding"] for item in data["data"]]

    async def _gemini_embed(self, texts: list[str]) -> list[list[float]]:
        api_key = self._settings.google_api_key
        if not api_key:
            raise ValueError(
                "GOOGLE_API_KEY is required when using the gemini provider"
            )

        base = "https://generativelanguage.googleapis.com/v1beta"
        url = (
            f"{base}/models/{self._model}:embedContent?key={api_key}"
        )
        embeddings: list[list[float]] = []

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            for text in texts:
                resp = await client.post(
                    url,
                    json={
                        "model": f"models/{self._model}",
                        "content": {"parts": [{"text": text}]},
                        "taskType": "RETRIEVAL_DOCUMENT",
                    },
                    headers={"Content-Type": "application/json"},
                )
                resp.raise_for_status()
                data = resp.json()
                embeddings.append(data["embedding"]["values"])

        return embeddings

    async def get_dimensions(self) -> int:
        """Return embedding dimensions, validating if needed."""
        if self._dimensions:
            return self._dimensions
        await self.validate()
        if self._dimensions is None:
            raise RuntimeError("Cannot determine embedding dimensions")
        return self._dimensions
