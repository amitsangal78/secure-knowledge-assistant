"""Python prompt for the three MCP tools. The team comes from the API key."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import warnings

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("TQDM_DISABLE", "1")
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

from ska.mcp_server import build_server

SERVER = build_server()
KEYS = ("hr_key", "finance_key", "general_key", "revoked_key")


def _print_body(raw: str) -> None:
    body = json.loads(raw)
    if body.get("answer") == "I don't know.":
        print("I don't know.")
        return
    if "detail" in body:
        print(body["detail"])
        return
    if body.get("sources") is not None:
        for row in body["sources"]:
            print(f"  {row['title']}")
        return
    for row in body.get("results") or []:
        print(f"  {row['title']} / {row['section']}")


def _call(name: str, arguments: dict) -> None:
    result = asyncio.run(SERVER.call_tool(name, arguments))
    _print_body(result.content[0].text)


def _tools() -> None:
    listed = asyncio.run(SERVER.list_tools())
    for tool in listed:
        props = list((tool.input_schema or {}).get("properties", {}))
        arguments = ", ".join(props) if props else "none"
        print(f"  {tool.name}({arguments})")


def main() -> None:
    os.environ["SKA_API_KEY"] = "general_key"
    print("MCP server: secure-knowledge-assistant")
    print("The team comes from SKA_API_KEY. Tool arguments have no team.")
    _tools()
    print("Commands: tools | key <api key> | list | search <query> | section <doc_id> <section_id> | quit")
    while True:
        try:
            line = input(f"{os.environ['SKA_API_KEY']}> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        if line == "quit":
            return
        if line == "tools":
            _tools()
            continue
        if line.startswith("key "):
            key = line.split(maxsplit=1)[1].strip()
            if key not in KEYS:
                print("Use hr_key, finance_key, general_key, or revoked_key.")
                continue
            os.environ["SKA_API_KEY"] = key
            continue
        if line == "list":
            _call("list_sources", {})
            continue
        if line.startswith("search "):
            _call("search_knowledge", {"query": line.split(maxsplit=1)[1]})
            continue
        if line.startswith("section "):
            parts = line.split()
            if len(parts) != 3:
                print("section <doc_id> <section_id>")
                continue
            _call("get_document_section", {"doc_id": parts[1], "section_id": parts[2]})
            continue
        print("Unknown command.")


if __name__ == "__main__":
    main()
