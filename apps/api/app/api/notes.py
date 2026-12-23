from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.auth.dependencies import CurrentUser
from app.notes.store import Note, NoteStore

router = APIRouter(prefix="/notes", tags=["notes"])


def get_note_store(request: Request) -> NoteStore:
    return request.app.state.note_store


Notes = Annotated[NoteStore, Depends(get_note_store)]


@router.get("")
async def list_notes(user: CurrentUser, store: Notes) -> list[Note]:
    return await store.all_for(user.email)


@router.delete("/{note_id}", status_code=204)
async def delete_note(note_id: UUID, user: CurrentUser, store: Notes) -> None:
    if not await store.remove(user.email, note_id):
        raise HTTPException(404, "This note no longer exists.")
