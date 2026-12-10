"""Print the retrieval steps: sections, metadata, an embedding, and the reranked hits."""

from __future__ import annotations

import logging
import warnings
from pathlib import Path

logging.disable(logging.WARNING)
warnings.filterwarnings("ignore")

from ska.corpus import load_corpus
from ska.retrieve import ranked_hits
from ska.textutil import EMBED_DIM, embed

ROOT = Path(__file__).resolve().parents[1]
QUERY = "how many days of annual leave"


def main() -> None:
    documents = load_corpus(ROOT / "data" / "knowledge" / "documents")
    leave = next(document for document in documents if document.doc_id == "hr-leave-policy")
    print(f"split: {leave.title} -> {len(leave.sections)} sections")
    for section in leave.sections:
        print(f"  {section.heading} | team={section.team} date={section.doc_date} version={section.version}")
    sample = leave.sections[0]
    vector = embed(f"{sample.heading}\n{sample.body}")
    print(f"embedding: {sample.heading} -> {len(vector)} numbers (dimension {EMBED_DIM})")
    print(f"reranked for: {QUERY}")
    for hit in ranked_hits(documents, "hr", QUERY)[:3]:
        print(f"  {hit['title']} v{hit['version']} / {hit['section']} / team={hit['team']}")


if __name__ == "__main__":
    main()
