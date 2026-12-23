"""Cognio's map tools as an MCP server, so other AI apps on this computer can use them.

Start it with: uv run python -m app.mcp_server
It has only public map data: no accounts, documents, notes or keys.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError as McpToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from app.agents import map_tools
from app.agents.tools import Tool, ToolError
from app.core.database import create_tables, open_database
from app.places.roads import RoadRouter
from app.places.store import PlaceStore

READS_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False)


@asynccontextmanager
async def lifespan(_: MCPServer) -> AsyncIterator[tuple[PlaceStore, RoadRouter]]:
    engine = open_database("sqlite+aiosqlite:///:memory:")  # Never the app's own database.
    await create_tables(engine)
    store = PlaceStore(engine)
    await store.load_files()
    async with httpx2.AsyncClient() as client:
        yield store, RoadRouter(client)
    await engine.dispose()


server = MCPServer("Cognio places", lifespan=lifespan)


async def _run[Input: BaseModel](tool: Tool[Input], request: Input) -> str:
    try:
        return await tool.run(request)
    except ToolError as error:
        raise McpToolError(str(error)) from error


@server.tool(annotations=READS_ONLY)
async def find_places(request: map_tools.FindPlacesInput, context: Context) -> str:
    """Find places of one category near an area or landmark in Lucknow, closest first."""
    store, _ = context.request_context.lifespan_context
    return await _run(map_tools.find_places(store, []), request)


@server.tool(annotations=READS_ONLY)
async def measure_distance(request: map_tools.DistanceInput, context: Context) -> str:
    """Measure the distance between two places in Lucknow, by car and in a straight line."""
    store, roads = context.request_context.lifespan_context
    return await _run(map_tools.measure_distance(store, roads, []), request)


if __name__ == "__main__":
    server.run()  # Uses stdio: the other app starts this program and talks to it directly.
