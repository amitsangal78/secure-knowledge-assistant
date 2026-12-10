"""MCP stdio server. The team comes from SKA_API_KEY, never from a tool argument."""

from __future__ import annotations

import asyncio
import json
import os

from mcp import Client
from mcp.server.mcpserver import MCPServer

from ska.api import corpus_path
from ska.auth import authenticate
from ska.corpus import Document, load_corpus
from ska.tools import KnowledgeTools

UNAUTHORIZED = {"detail": "Unauthorized"}


def build_server(documents: list[Document] | None = None) -> MCPServer:
    server = MCPServer("secure-knowledge-assistant")
    cache: dict[str, list[Document] | None] = {"documents": documents}

    def corpus() -> list[Document]:
        if cache["documents"] is None:
            cache["documents"] = load_corpus(corpus_path())
        return cache["documents"]

    def tools() -> KnowledgeTools | None:
        identity = authenticate(os.environ.get("SKA_API_KEY"))
        if identity is None:
            return None
        return KnowledgeTools(identity.team, corpus())

    @server.tool()
    def search_knowledge(query: str) -> dict:
        """Search the documents this key is allowed to read."""
        found = tools()
        if found is None:
            return dict(UNAUTHORIZED)
        return found.search_knowledge(query).body

    @server.tool()
    def get_document_section(doc_id: str, section_id: str) -> dict:
        """Fetch one section by document id and section id."""
        found = tools()
        if found is None:
            return dict(UNAUTHORIZED)
        return found.get_document_section(doc_id, section_id).body

    @server.tool()
    def list_sources() -> dict:
        """List the documents this key is allowed to see."""
        found = tools()
        if found is None:
            return dict(UNAUTHORIZED)
        return found.list_sources().body

    return server


_call_lock = asyncio.Lock()


async def connect_and_list_tools(server: MCPServer) -> list[dict]:
    """Open an MCP client connection and return the server's tools."""
    async with Client(server) as client:
        listed = await client.list_tools()
    tools = []
    for tool in listed.tools:
        schema = tool.input_schema or {}
        tools.append(
            {
                "name": tool.name,
                "description": tool.description or "",
                "arguments": list(schema.get("properties", {})),
            }
        )
    return tools


async def connect_and_call_tool(server: MCPServer, key: str | None, name: str, arguments: dict) -> dict:
    """Call one tool through the MCP client. The key is the server environment."""
    arguments = {item: value for item, value in arguments.items() if item != "team"}
    async with _call_lock:
        previous = os.environ.get("SKA_API_KEY")
        if key:
            os.environ["SKA_API_KEY"] = key
        else:
            os.environ.pop("SKA_API_KEY", None)
        try:
            async with Client(server) as client:
                result = await client.call_tool(name, arguments)
        finally:
            if previous is None:
                os.environ.pop("SKA_API_KEY", None)
            else:
                os.environ["SKA_API_KEY"] = previous
    raw = result.content[0].text if result.content else ""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"detail": "The tool call failed."}


def main() -> None:
    build_server().run("stdio")


if __name__ == "__main__":
    main()
