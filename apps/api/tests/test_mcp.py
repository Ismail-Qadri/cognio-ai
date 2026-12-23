import asyncio
import json

import pytest
from mcp import Client
from mcp.server import MCPServer

from app.agents.docs_tool import DocsInput, docs_tool
from app.agents.tools import ToolError
from app.mcp_server import server
from tests.test_places import client_for  # noqa: F401


def docs_server(*pages) -> MCPServer:
    fake = MCPServer("Fake docs")

    @fake.tool(structured_output=False)
    def microsoft_docs_search(query: str) -> str:
        if query == "crash":
            raise RuntimeError
        return json.dumps({"results": list(pages)})

    return fake


def page(url: str, length: int = 20) -> dict:
    return {"title": "Identities", "contentUrl": url, "content": "x" * length}


def search(fake: MCPServer | str, query: str = "managed identity") -> str:
    return asyncio.run(docs_tool(fake).run(DocsInput(query=query)))


def test_documentation_is_shortened_and_has_links():
    good = "https://learn.microsoft.com/azure/identity"
    found = search(docs_server(*[page(good, 9000)] * 8))

    assert found.count(good) == 5
    assert len(found) < 9000


def test_links_to_other_sites_are_left_out():
    with pytest.raises(ToolError, match="Nothing was found"):
        search(docs_server(page("https://evil.example/learn.microsoft.com")))


def test_problems_at_the_server_are_explained():
    with pytest.raises(ToolError, match="didn't work"):
        search(docs_server(), "crash")
    with pytest.raises(ToolError, match="isn't responding"):
        search("http://127.0.0.1:9/mcp")  # Nothing listens here.


# Cognio's own server


def use_places(name: str, **request):
    async def ask():
        async with Client(server) as client:
            tools = (await client.list_tools()).tools
            return tools, await client.call_tool(name, {"request": request})

    return asyncio.run(ask())


def test_other_apps_can_find_places(client_for):  # noqa: F811
    client_for("")  # Uses the small test city and keeps the tests offline.
    tools, result = use_places("find_places", near="Old Town", category="hospital")

    assert {tool.name for tool in tools} == {"find_places", "measure_distance"}
    assert all(tool.annotations.read_only_hint for tool in tools)
    assert not result.is_error
    assert "Near Hospital" in result.content[0].text


def test_other_apps_get_a_readable_problem(client_for):  # noqa: F811
    client_for("")
    _, result = use_places("measure_distance", start="Atlantis", end="Old Town")

    assert result.is_error
    assert "only covers Testville" in result.content[0].text
