"""HTTP API. A bad key is rejected before any section is read."""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ska.agent import run_agent
from ska.audit import write_audit
from ska.auth import Identity, authenticate
from ska.corpus import Document, load_corpus
from ska.index import connect, ensure_schema
from ska.retrieve import ranked_hits
from ska.mcp_page import render_mcp_page
from ska.page import render_page
from ska.textutil import REFUSAL
from ska.tools import KnowledgeTools

UNAUTHORIZED = "Unauthorized"


class AskBody(BaseModel):
    question: str


class SearchBody(BaseModel):
    query: str


class SectionBody(BaseModel):
    doc_id: str
    section_id: str


class McpCall(BaseModel):
    name: str
    arguments: dict = {}


def corpus_path() -> Path:
    override = os.environ.get("CORPUS_DIR")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "data" / "knowledge" / "documents"


def create_app(
    read_sections: Callable[[], None] | None = None,
    documents: list[Document] | None = None,
    audit: Callable[..., None] | None = None,
    connection=None,
) -> FastAPI:
    from ska.mcp_server import build_server, connect_and_call_tool, connect_and_list_tools

    app = FastAPI()
    mcp = build_server(documents)
    cache: dict[str, list[Document] | None] = {"documents": documents}
    if connection is None and os.environ.get("SKA_AUDIT") == "1":
        connection = _connect_for_audit()

    def corpus() -> list[Document]:
        if cache["documents"] is None:
            cache["documents"] = load_corpus(corpus_path())
        return cache["documents"]

    def search(query: str, team: str) -> list[dict]:
        if read_sections is not None:
            read_sections()
        return ranked_hits(corpus(), team, query)

    def record(team: str | None, tool: str, query: str | None, outcome: str) -> None:
        if audit is not None:
            audit(team=team, tool=tool, query=query, outcome=outcome)
        if connection is not None:
            write_audit(connection, team=team, tool=tool, query=query, outcome=outcome)

    def require_key(raw: str | None, tool: str) -> Identity:
        identity = authenticate(raw)
        if identity is None:
            record(None, tool, None, "unauthorized")
            raise HTTPException(status_code=401, detail=UNAUTHORIZED)
        return identity

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return render_page()

    @app.get("/mcp", response_class=HTMLResponse)
    def mcp_page() -> str:
        return render_mcp_page()

    @app.get("/mcp/tools")
    async def mcp_tools() -> list:
        return await connect_and_list_tools(mcp)

    @app.post("/mcp/call")
    async def mcp_call(body: McpCall, x_api_key: str | None = Header(default=None)) -> dict:
        return await connect_and_call_tool(mcp, x_api_key, body.name, body.arguments)

    @app.post("/ask")
    def ask(body: AskBody, x_api_key: str | None = Header(default=None)) -> dict:
        identity = require_key(x_api_key, "ask")
        if not body.question.strip():
            raise HTTPException(status_code=400, detail="Question is required")
        result = run_agent(body.question, identity.team, search)
        outcome = "not_found" if result["answer"] == REFUSAL else "answered"
        record(identity.team, "ask", body.question, outcome)
        return {"answer": result["answer"], "citations": result["citations"]}

    @app.post("/tools/search_knowledge")
    def search_knowledge(body: SearchBody, x_api_key: str | None = Header(default=None)) -> dict:
        identity = require_key(x_api_key, "search_knowledge")
        result = KnowledgeTools(identity.team, corpus()).search_knowledge(body.query)
        outcome = "answered" if result.body.get("results") else "not_found"
        record(identity.team, "search_knowledge", body.query, outcome)
        return result.body

    @app.post("/tools/get_document_section")
    def get_document_section(body: SectionBody, x_api_key: str | None = Header(default=None)) -> dict:
        identity = require_key(x_api_key, "get_document_section")
        result = KnowledgeTools(identity.team, corpus()).get_document_section(body.doc_id, body.section_id)
        if result.body.get("results"):
            record(identity.team, "get_document_section", body.doc_id, "answered")
        else:
            record(identity.team, "get_document_section", None, "not_found")
        return result.body

    @app.post("/tools/list_sources")
    def list_sources(x_api_key: str | None = Header(default=None)) -> dict:
        identity = require_key(x_api_key, "list_sources")
        result = KnowledgeTools(identity.team, corpus()).list_sources()
        record(identity.team, "list_sources", None, "answered")
        return result.body

    return app


def _connect_for_audit():
    url = os.environ.get("DATABASE_URL")
    if not url:
        return None
    for _ in range(10):
        try:
            connection = connect(url)
            ensure_schema(connection)
            return connection
        except Exception:
            time.sleep(1)
    return None
