from typing import Protocol

import httpx2

from app.ai.gateway import ModelError
from app.ai.gemini import network_error, provider_error

# Vectors from different models can't be compared. Changing either value means embedding
# every stored document again.
EMBEDDING_MODEL = "models/gemini-embedding-2"
EMBEDDING_DIMENSIONS = 768

EMBEDDING_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/{EMBEDDING_MODEL}:batchEmbedContents"
)


class Embedder(Protocol):
    """Turns text into vectors, so that texts with similar meaning are close together."""

    async def embed_document(self, name: str, texts: list[str]) -> list[list[float]]: ...

    async def embed_question(self, question: str) -> list[float]: ...


class GeminiEmbedder:
    def __init__(self, client: httpx2.AsyncClient, api_key: str) -> None:
        self._client = client
        self._headers = {"x-goog-api-key": api_key}

    # The prefixes are part of how this model was trained. They tell it which text
    # is a question and which might contain the answer.
    async def embed_document(self, name: str, texts: list[str]) -> list[list[float]]:
        return await self._embed([f"title: {name} | text: {text}" for text in texts])

    async def embed_question(self, question: str) -> list[float]:
        return (await self._embed([f"task: question answering | query: {question}"]))[0]

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        requests = [
            {
                "model": EMBEDDING_MODEL,
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": EMBEDDING_DIMENSIONS,
            }
            for text in texts
        ]
        try:
            response = await self._client.post(
                EMBEDDING_URL, headers=self._headers, json={"requests": requests}
            )
        except httpx2.RequestError as error:
            raise network_error(error) from error

        if response.status_code == 429:
            raise ModelError("Too many documents at once. Please try again in a minute.", 429)
        if response.is_error:
            raise provider_error(response)

        vectors = [item["values"] for item in response.json().get("embeddings", [])]
        if len(vectors) != len(texts):
            raise ModelError("The document could not be processed. Please try again.", 502)
        return vectors
