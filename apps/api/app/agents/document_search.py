import re
from html import unescape

from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError
from app.ai.embeddings import Embedder
from app.ai.gateway import ModelError
from app.documents.prompt import format_excerpts
from app.documents.store import DocumentStore, FoundChunk

RESULTS_PER_SEARCH = 4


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
        sources.extend(chunk for chunk in found if chunk not in sources)
        return format_excerpts([(sources.index(chunk) + 1, chunk) for chunk in found])

    return Tool(
        name="search_documents",
        description=(
            "Search the user's own uploaded documents. Search again with different words if the "
            "first results don't help. Use one search for each separate topic."
        ),
        input=SearchInput,
        run=run,
        label=lambda request: f"Search your documents for “{request.query}”",
        show=_places,
    )
