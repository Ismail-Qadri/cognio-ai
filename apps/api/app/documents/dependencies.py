from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.ai.embeddings import Embedder, GeminiEmbedder
from app.core.config import Settings, get_settings
from app.documents.store import DocumentStore


def get_document_store(request: Request) -> DocumentStore:
    return request.app.state.document_store


def get_embedder(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> Embedder:
    key = settings.gemini_api_key
    if key is None or not key.get_secret_value():
        raise HTTPException(503, "The AI model is not configured.")
    return GeminiEmbedder(request.app.state.http_client, key.get_secret_value())


Store = Annotated[DocumentStore, Depends(get_document_store)]
CurrentEmbedder = Annotated[Embedder, Depends(get_embedder)]
