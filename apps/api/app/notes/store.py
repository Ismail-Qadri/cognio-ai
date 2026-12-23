from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Column, DateTime, String, Table, Text, Uuid, delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.database import metadata

notes = Table(
    "notes",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", String, nullable=False, index=True),
    Column("title", String, nullable=False),
    Column("content", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


class Note(BaseModel):
    id: UUID
    title: str
    content: str
    created_at: datetime


class NoteStore:
    """Every method takes the owner's email, so nobody can reach another person's notes."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add(self, email: str, note_id: UUID, title: str, content: str) -> None:
        """Adding the same id again changes nothing, so repeating a step is safe."""
        values = {
            "id": note_id,
            "email": email,
            "title": title,
            "content": content,
            "created_at": datetime.now(UTC),
        }
        try:
            async with self._engine.begin() as connection:
                await connection.execute(insert(notes), values)
        except IntegrityError:
            pass  # This note was already saved.

    async def all_for(self, email: str) -> list[Note]:
        query = select(notes).where(notes.c.email == email).order_by(notes.c.created_at.desc())
        async with self._engine.connect() as connection:
            rows = (await connection.execute(query)).mappings()
            return [Note.model_validate(dict(row)) for row in rows]

    async def count(self, email: str) -> int:
        query = select(func.count()).select_from(notes).where(notes.c.email == email)
        async with self._engine.connect() as connection:
            return (await connection.execute(query)).scalar_one()

    async def remove(self, email: str, note_id: UUID) -> bool:
        async with self._engine.begin() as connection:
            result = await connection.execute(
                delete(notes).where(notes.c.id == note_id, notes.c.email == email)
            )
        return result.rowcount > 0
