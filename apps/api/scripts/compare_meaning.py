"""See how embeddings measure meaning. Change the sentences and guess the order first.

Run from apps/api:  uv run python -m scripts.compare_meaning
"""

import asyncio

import httpx2

from app.ai.embeddings import GeminiEmbedder
from app.core.config import get_settings
from app.documents.store import similarity

QUESTION = "How much holiday do staff receive?"
TEXTS = [
    "Employees get 24 days of paid leave each year.",  # Same meaning, different words.
    "Staff receive a new laptop on a public holiday.",  # Same words, different meaning.
    "The server restarts at midnight.",
]


async def main() -> None:
    key = get_settings().gemini_api_key
    if key is None:
        raise SystemExit("Add COGNIO_GEMINI_API_KEY to your .env file first.")
    async with httpx2.AsyncClient(timeout=60) as client:
        embedder = GeminiEmbedder(client, key.get_secret_value())
        question = await embedder.embed_question(QUESTION)
        vectors = await embedder.embed_document("Example", TEXTS)

    print(f"Question: {QUESTION}\n")
    scores = [(similarity(question, vector), text) for vector, text in zip(vectors, TEXTS)]
    for score, text in sorted(scores, reverse=True):
        print(f"{score:.3f}  {text}")


if __name__ == "__main__":
    asyncio.run(main())
