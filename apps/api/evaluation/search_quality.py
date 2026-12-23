"""Measure how often each kind of search finds the right text.

Run from apps/api:  uv run python -m evaluation.search_quality
Add --final to use the questions kept aside for the final decision.
Add --rerank to also test reranking, which calls the AI model once for each question.
The first run takes about 3 minutes, because the free embedding limit is 100 texts a minute.
"""

import asyncio
import hashlib
import json
import sys
import time
from functools import partial
from pathlib import Path

import httpx2

from app.ai.embeddings import EMBEDDING_MODEL, GeminiEmbedder
from app.ai.gateway import ModelError
from app.ai.gemini import GeminiGateway
from app.core.config import get_settings
from app.documents.ranking import fuse, rank_by_words, reserve_for_words
from app.documents.reader import split_text
from app.documents.store import similarity
from evaluation.reranker import rerank

DATA = Path(__file__).resolve().parents[3] / "datasets" / "evaluation"
CACHE = Path(__file__).parent / ".embedding-cache.json"
BATCH = 45
FILE = "questions-final.json" if "--final" in sys.argv else "questions.json"
CANDIDATES = 20


async def retry(call):
    """Free limits reset every minute, so wait and try again."""
    for _ in range(5):
        try:
            return await call()
        except ModelError as error:
            print(f"  waiting a minute: {error.message}", flush=True)
            await asyncio.sleep(61)
    return await call()


class CachedEmbedder:
    """Saves vectors in a file, so later runs are quick and use no quota."""

    def __init__(self, embedder: GeminiEmbedder) -> None:
        self._embedder = embedder
        self._saved = json.loads(CACHE.read_text()) if CACHE.exists() else {}

    @staticmethod
    def _key(*parts: str) -> str:
        return hashlib.sha256("\n".join((EMBEDDING_MODEL, *parts)).encode()).hexdigest()

    async def document(self, name: str, texts: list[str]) -> list[list[float]]:
        missing = [text for text in texts if self._key(name, text) not in self._saved]
        for start in range(0, len(missing), BATCH):
            batch = missing[start : start + BATCH]
            vectors = await retry(lambda batch=batch: self._embedder.embed_document(name, batch))
            self._save({self._key(name, t): v for t, v in zip(batch, vectors, strict=True)})
        return [self._saved[self._key(name, text)] for text in texts]

    async def question(self, text: str) -> list[float]:
        key = self._key("question", text)
        if key not in self._saved:
            self._save({key: await retry(lambda: self._embedder.embed_question(text))})
        return self._saved[key]

    def _save(self, new: dict[str, list[float]]) -> None:
        self._saved |= new
        CACHE.write_text(json.dumps(self._saved))


def tidy(text: str) -> str:
    return " ".join(text.split())


def first_correct_place(ranking: list[int], correct: set[int]) -> int | None:
    return next((place for place, i in enumerate(ranking, start=1) if i in correct), None)


def report(title: str, places: list[int | None]) -> None:
    def share(limit: int) -> str:
        return f"{sum(p is not None and p <= limit for p in places) / len(places):>7.0%}"

    average = sum(1 / place if place else 0 for place in places) / len(places)
    print(f"{title:<24}{share(1)}{share(3)}{share(6)}{average:>8.2f}")


async def main() -> None:
    settings = get_settings()
    if settings.gemini_api_key is None:
        raise SystemExit("Add COGNIO_GEMINI_API_KEY to your .env file first.")
    key = settings.gemini_api_key.get_secret_value()
    questions = json.loads((DATA / FILE).read_text(encoding="utf-8"))

    async with httpx2.AsyncClient(timeout=90) as client:
        embedder = CachedEmbedder(GeminiEmbedder(client, key))
        gateway = GeminiGateway(client, key, settings.gemini_model)

        texts: list[str] = []
        vectors: list[list[float]] = []
        for path in sorted((DATA / "fastapi-docs").glob("*.md")):
            pieces = split_text(path.read_text(encoding="utf-8"))
            texts += pieces
            vectors += await embedder.document(path.name, pieces)
        print(f"{len(texts)} pieces of text, {len(questions)} questions\n")

        results: dict[str, list[int | None]] = {}
        rerank_seconds = []
        for item in questions:
            question = item["question"]
            wanted = [tidy(text) for text in item["answer_contains"]]
            correct = {i for i, t in enumerate(texts) if any(w in tidy(t) for w in wanted)}
            if not correct:
                raise SystemExit(f"No text contains the answer to: {question}")

            vector = await embedder.question(question)
            scores = [similarity(vector, one) for one in vectors]
            by_meaning = sorted(range(len(texts)), key=lambda i: scores[i], reverse=True)
            by_words = rank_by_words(question, texts)
            rankings = {
                "Meaning": by_meaning,
                "Words": by_words,
                "Both, equally": fuse(by_meaning, by_words),
                "5 meaning + 1 word": reserve_for_words(by_meaning, by_words, 6, 1),
                "4 meaning + 2 word": reserve_for_words(by_meaning, by_words, 6, 2),
            }

            if "--rerank" in sys.argv:
                half = CANDIDATES // 2
                top = list(dict.fromkeys(by_meaning[:half] + by_words[:half]))
                request = partial(rerank, gateway, question, [texts[i] for i in top])
                started = time.perf_counter()
                order = await retry(request)
                rerank_seconds.append(time.perf_counter() - started)
                rankings["Reranked by AI"] = [top[i] for i in order]

            for name, ranking in rankings.items():
                results.setdefault(name, []).append(first_correct_place(ranking, correct))

    for kind in ("everyday", "exact", None):
        chosen = [n for n, item in enumerate(questions) if kind in (None, item["kind"])]
        print(f"{(kind or 'all').capitalize()} questions ({len(chosen)})")
        print(f"{'':<24}{'top 1':>7}{'top 3':>7}{'top 6':>7}{'MRR':>8}")
        for name, places in results.items():
            report(name, [places[n] for n in chosen])
        print()

    for name, places in results.items():
        missed = [q["question"] for q, p in zip(questions, places) if p is None or p > 6]
        if missed:
            print(f"{name} missed: {missed}")
    if rerank_seconds:
        middle = sorted(rerank_seconds)[len(rerank_seconds) // 2]
        print(f"\nReranking adds about {middle:.1f}s to a question.")


if __name__ == "__main__":
    asyncio.run(main())
