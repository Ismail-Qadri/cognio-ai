import re
from html import unescape

from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError
from app.ai.embeddings import Embedder
from app.ai.gateway import ModelError
from app.documents.prompt import format_excerpts
from app.documents.reader import join_pieces
from app.documents.store import Document, DocumentStore, FoundChunk

RESULTS_PER_SEARCH = 4


class ReadInput(BaseModel):
    document: str = Field(max_length=200, description="The exact name of the document")


class SearchInput(BaseModel):
    query: str = Field(
        min_length=2, max_length=300, description="What to look for, as a short question"
    )


def _places(output: str) -> str:
    """List where the text was found. The answer shows the text of the sources it cites."""
    found = re.findall(r'<excerpt number="\d+" document="(.*?)" page="(.*?)">', output)
    return "\n".join(
        unescape(name) + ("" if page == "unknown" else f", page {page}")
        for name, page in dict.fromkeys(found)
    )


def _number(found: list[FoundChunk], sources: list[FoundChunk]) -> list[tuple[int, FoundChunk]]:
    """Give each piece its source number, adding the new ones to the list."""
    sources.extend(chunk for chunk in found if chunk not in sources)
    return [(sources.index(chunk) + 1, chunk) for chunk in found]


def document_search(
    email: str, store: DocumentStore, embedder: Embedder, sources: list[FoundChunk]
) -> Tool[SearchInput]:
    """Search one person's documents. The model can't choose whose, because it never sees `email`.

    New results are added to `sources`, so numbers like [3] stay correct over several searches.
    """

    async def run(request: SearchInput) -> str:
        try:
            vector = await embedder.embed_question(request.query)
        except ModelError as error:
            raise ToolError(error.message) from error
        found = await store.search(email, vector, request.query, RESULTS_PER_SEARCH)
        if not found:
            raise ToolError("There are no documents to search.")
        return (
            f"{format_excerpts(_number(found, sources))}\n\n"
            "These are only the closest parts. To count or list everything, use read_document."
        )

    return Tool(
        name="search_documents",
        description=(
            "Search the user's own uploaded documents. Search again with different words if the "
            "first results don't help. Use one search for each separate topic. It returns only a few "
            "parts, so don't use it to count, list everything or summarise."
        ),
        input=SearchInput,
        run=run,
        label=lambda request: f"Search your documents for “{request.query}”",
        show=_places,
    )


def document_reader(
    email: str, store: DocumentStore, available: list[Document], sources: list[FoundChunk]
) -> Tool[ReadInput]:
    """Read a whole document. The upload limit keeps every document short enough for this."""

    async def run(request: ReadInput) -> str:
        wanted = request.document.strip().casefold()
        document = next((one for one in available if one.name.casefold() == wanted), None)
        if document is None:
            names = ", ".join(one.name for one in available)
            raise ToolError(f"There is no document with that name. The documents are: {names}")
        numbered = _number(await store.read(email, document.id), sources)
        texts = join_pieces([chunk.text for _, chunk in numbered])
        return format_excerpts(
            [
                (number, chunk.model_copy(update={"text": text}))
                for (number, chunk), text in zip(numbered, texts, strict=True)
            ]
        )

    return Tool(
        name="read_document",
        description=(
            "Read one whole document from start to finish. Use it to count, list everything, "
            "summarise, or check that something is missing. For one fact, search instead."
        ),
        input=ReadInput,
        run=run,
        label=lambda request: f"Read all of {request.document}",
        show=_places,
    )
