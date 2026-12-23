import asyncio
from pathlib import PurePath
from uuid import UUID

from fastapi import APIRouter, HTTPException, UploadFile

from app.ai.gateway import ModelError
from app.auth.dependencies import CurrentUser
from app.documents.dependencies import CurrentEmbedder, Store
from app.documents.reader import UnreadableDocument, read_document
from app.documents.store import Document
from app.usage.dependencies import Limiter, use_message

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_BYTES = 4_000_000
MAX_DOCUMENTS = 10


@router.get("")
async def list_documents(user: CurrentUser, store: Store) -> list[Document]:
    return await store.all_for(user.email)


@router.post("", status_code=201)
async def add_document(
    file: UploadFile, user: CurrentUser, store: Store, embedder: CurrentEmbedder, limiter: Limiter
) -> Document:
    if await store.count(user.email) >= MAX_DOCUMENTS:
        raise HTTPException(409, f"You can keep {MAX_DOCUMENTS} documents. Delete one first.")

    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "This file is larger than 4 MB.")

    name = PurePath((file.filename or "Document").replace("\\", "/")).name[-200:]
    try:
        # Reading a PDF is slow work for the processor, so it runs in another thread.
        chunks = await asyncio.to_thread(read_document, name, content)
    except UnreadableDocument as error:
        raise HTTPException(422, str(error)) from error

    # Embedding uses the shared free quota, so adding a document counts as one message.
    day = await use_message(user, limiter)
    try:
        vectors = await embedder.embed_document(name, [chunk.text for chunk in chunks])
    except ModelError as error:
        await limiter.give_back(user.email, day)
        raise HTTPException(error.status_code, error.message) from error
    return await store.add(user.email, name, chunks, vectors)


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: UUID, user: CurrentUser, store: Store) -> None:
    if not await store.remove(user.email, document_id):
        raise HTTPException(404, "This document no longer exists.")
