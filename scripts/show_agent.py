"""Print the LangGraph route for one answered question and one refusal."""

from __future__ import annotations

import logging
import warnings
from pathlib import Path

logging.disable(logging.WARNING)
warnings.filterwarnings("ignore")

from ska.agent import rewrite_query, run_agent
from ska.corpus import load_corpus
from ska.retrieve import ranked_hits

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("hr", "How many days of annual leave do employees get?"),
    ("general", "What is the company's policy on pets in the office?"),
)


def main() -> None:
    documents = load_corpus(ROOT / "data" / "knowledge" / "documents")

    def search(query: str, team: str) -> list[dict]:
        return ranked_hits(documents, team, query)

    print("graph: retrieve, then answer, or rewrite once and retrieve again")
    for team, question in CASES:
        result = run_agent(question, team, search)
        route = "retrieve -> answer"
        if result["rewrites"]:
            route = "retrieve -> rewrite -> retrieve -> answer"
        print()
        print(f"question: {question}")
        print(f"team from key: {team}")
        print(f"route: {route}")
        print(f"searches: {result['searches']}")
        print(f"rewrites: {result['rewrites']}")
        if result["rewrites"]:
            print(f"rewritten query: {rewrite_query(question)}")
        print(f"answer: {result['answer']}")
        if result["citations"]:
            for item in result["citations"]:
                print(f"citation: {item['title']} / {item['section']} / version {item['version']}")
        else:
            print("citations: none")


if __name__ == "__main__":
    main()
