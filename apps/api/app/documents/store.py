from datetime import UTC, datetime
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    Uuid,
    delete,
    func,
    insert,
    select,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from app.ai.embeddings import EMBEDDING_DIMENSIONS
from app.core.database import metadata
from app.documents.reader import Chunk

documents = Table(
    "documents",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", String, nullable=False, index=True),
    Column("name", String, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)
document_chunks = Table(
    "document_chunks",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("document_id", ForeignKey("documents.id"), nullable=False, index=True),
    Column("position", Integer, nullable=False),
    Column("page", Integer),
    Column("text", Text, nullable=False),
    # PostgreSQL has a real vector type. SQLite, used on a laptop, stores a plain list.
    Column(
        "embedding", Vector(EMBEDDING_DIMENSIONS).with_variant(JSON(), "sqlite"), nullable=False
    ),
)


class Document(BaseModel):
    id: UUID
    name: str
    created_at: datetime


class FoundChunk(BaseModel):
    document: str
    page: int | None
    text: str


class DocumentStore:
    """Every method takes the owner's email, so nobody can reach another person's documents."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add(
        self, email: str, name: str, chunks: list[Chunk], vectors: list[list[float]]
    ) -> Document:
        document = Document(id=uuid4(), name=name, created_at=datetime.now(UTC))
        rows = [
            {
                "id": uuid4(),
                "document_id": document.id,
                "position": position,
                "page": chunk.page,
                "text": chunk.text,
                "embedding": vector,
            }
            for position, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
        ]
        # One transaction, so a failure never leaves half a document behind.
        async with self._engine.begin() as connection:
            await connection.execute(insert(documents), {"email": email, **document.model_dump()})
            await connection.execute(insert(document_chunks), rows)
        return document

    async def all_for(self, email: str) -> list[Document]:
        query = (
            select(documents)
            .where(documents.c.email == email)
            .order_by(documents.c.created_at.desc())
        )
        async with self._engine.connect() as connection:
            rows = (await connection.execute(query)).mappings()
            return [Document.model_validate(dict(row)) for row in rows]

    async def count(self, email: str) -> int:
        query = select(func.count()).select_from(documents).where(documents.c.email == email)
        async with self._engine.connect() as connection:
            return (await connection.execute(query)).scalar_one()

    async def remove(self, email: str, document_id: UUID) -> bool:
        owned = select(documents.c.id).where(
            documents.c.id == document_id, documents.c.email == email
        )
        async with self._engine.begin() as connection:
            await connection.execute(
                delete(document_chunks).where(document_chunks.c.document_id.in_(owned))
            )
            result = await connection.execute(
                delete(documents).where(documents.c.id == document_id, documents.c.email == email)
            )
        return result.rowcount > 0

    async def search(self, email: str, vector: list[float], limit: int) -> list[FoundChunk]:
        """Find the pieces of this person's documents that are closest in meaning."""
        query = (
            select(
                documents.c.name.label("document"),
                document_chunks.c.page,
                document_chunks.c.text,
                document_chunks.c.embedding,
            )
            .join(documents, documents.c.id == document_chunks.c.document_id)
            .where(documents.c.email == email)
        )
        if self._engine.dialect.name == "postgresql":
            distance = document_chunks.c.embedding.cosine_distance(vector)
            query = query.order_by(distance).limit(limit)

        async with self._engine.connect() as connection:
            rows = (await connection.execute(query)).all()

        if self._engine.dialect.name != "postgresql":
            rows = sorted(rows, key=lambda row: similarity(row.embedding, vector), reverse=True)
        return [FoundChunk(document=r.document, page=r.page, text=r.text) for r in rows[:limit]]


def similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity: 1 means the same direction, and 0 means unrelated."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    lengths = sum(x * x for x in a) ** 0.5 * sum(y * y for y in b) ** 0.5
    return dot / lengths if lengths else 0.0
