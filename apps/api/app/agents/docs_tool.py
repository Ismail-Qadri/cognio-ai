"""Searches Microsoft's documentation through its public MCP server, which needs no key.

An MCP server can describe its own tools, but we write the description and input ourselves and
use only one tool by name. If the server changes, it can't give our agent new powers or orders.
"""

import json
from urllib.parse import urlparse

from mcp import Client
from mcp.server import MCPServer
from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError

URL = "https://learn.microsoft.com/api/mcp"
SECONDS = 15
MAX_RESULTS = 5
MAX_LENGTH = 1500  # Characters for each result. The full reply can be 25,000 long.


class DocsInput(BaseModel):
    query: str = Field(min_length=3, max_length=200)


def _readable(reply: str) -> str:
    parts = []
    for one in json.loads(reply)["results"]:
        url = str(one["contentUrl"])
        if urlparse(url).scheme == "https" and urlparse(url).hostname == "learn.microsoft.com":
            parts.append(f"{one['title']}\n{url}\n{one['content'][:MAX_LENGTH]}")
    return "\n\n".join(parts[:MAX_RESULTS])


def docs_tool(server: str | MCPServer = URL) -> Tool[DocsInput]:
    async def run(request: DocsInput) -> str:
        try:
            async with Client(server, read_timeout_seconds=SECONDS) as client:
                result = await client.call_tool("microsoft_docs_search", {"query": request.query})
            if result.is_error:
                raise ToolError("The documentation search didn't work. Try other words.")
            found = _readable(result.content[0].text)
        except ToolError:
            raise
        except Exception as error:  # Anything can go wrong at someone else's server.
            raise ToolError("The documentation server isn't responding.") from error
        if not found:
            raise ToolError("Nothing was found. Try other words.")
        return found

    return Tool(
        name="search_microsoft_docs",
        description=(
            "Search the official documentation for Microsoft products: Azure, C#, .NET, "
            "TypeScript on Azure, SQL Server, Windows, GitHub Copilot and similar. Use it only for "
            "questions about these. In the answer, link the pages you used."
        ),
        input=DocsInput,
        run=run,
        label=lambda request: f"Search Microsoft's documentation for “{request.query}”",
    )
