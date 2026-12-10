"""Compare handbook chapter chunks with subsection chunks for questions 15–35."""

from __future__ import annotations

from ska.agent import run_agent
from ska.corpus import Document, handbook_as_chapters
from ska.retrieve import ranked_hits

HANDBOOK_QUESTIONS = (
    (15, "How many days a year can I work from another country, and how early must I ask?", ("5.3",)),
    (16, "How much is the home office stipend?", ("5.4",)),
    (17, "How long does a Performance Improvement Plan last, and how often are there check-ins?", ("6.6",)),
    (18, "How much of my degree tuition does the Company pay, and when must I repay it?", ("7.4",)),
    (19, "What is the retirement match?", ("8.3",)),
    (20, "How many counselling sessions does the EAP offer?", ("8.5",)),
    (21, "How often are laptops replaced?", ("9.2",)),
    (22, "Where is the assembly point at the Pune office?", ("10.3",)),
    (23, "What data classification applies to compensation data?", ("11.5",)),
    (24, "What is the on-call allowance?", ("19.4",)),
    (25, "How much is the referral bonus and when is it paid?", ("20.3",)),
    (26, "What relocation lump sum applies to an international move, and when must it be repaid?", ("21.2", "21.3")),
    (27, "What does the Singapore office provide instead of a cafeteria?", ("22.3",)),
    (28, "How many paid volunteering days are there, and what donations are matched?", ("23.5",)),
    (29, "How soon must a new manager complete Manager Essentials training?", ("24.2",)),
    (30, "What severance applies in a restructuring?", ("18.8",)),
    (31, "Within how many working days must a post-incident review be written?", ("19.8",)),
    (32, "What is the notice period for a confirmed people manager?", ("3.6",)),
    (33, "How long do I have to report a lost laptop, and how long to report an accident?", ("11.3", "10.6")),
    (34, "How long is probation for someone who joins as a people manager?", ("3.5",)),
    (35, "When does a Severity 1 incident escalate if no one acknowledges it?", ("19.3",)),
)


def compare_chunking(documents: list[Document]) -> str:
    chapters = handbook_as_chapters(documents)
    rows = []
    for number, question, expected in HANDBOOK_QUESTIONS:
        rows.append(
            {
                "number": number,
                "expected": expected,
                "subsection_hit": _hit(documents, question, expected, chapters=False),
                "subsection_cited": _cited(documents, question, expected),
                "chapter_hit": _hit(chapters, question, expected, chapters=True),
                "chapter_cited": _cited(chapters, question, expected),
            }
        )
    return _report(rows)


def _hit(documents: list[Document], question: str, expected: tuple[str, ...], *, chapters: bool) -> bool:
    hits = ranked_hits(documents, "general", question)[:5]
    labels = [f"{hit.get('section_number') or ''} {hit.get('section') or ''}" for hit in hits]
    if chapters:
        return any(_chapter_number(item) in label for item in expected for label in labels)
    return any(item in label for item in expected for label in labels)


def _cited(documents: list[Document], question: str, expected: tuple[str, ...]) -> bool:
    def search(query: str, team: str) -> list[dict]:
        return ranked_hits(documents, team, query)

    result = run_agent(question, "general", search)
    text = " ".join(
        f"{item.get('chapter') or ''} {item.get('section') or ''}" for item in result["citations"]
    )
    return any(item in text for item in expected)


def _chapter_number(section_id: str) -> str:
    return section_id.split(".", 1)[0]


def _report(rows: list[dict]) -> str:
    count = len(rows)
    lines = [
        "# Handbook chunking comparison",
        "",
        "Questions 15–35. Hit rate at 5 is the share of questions whose expected section is in the top 5.",
        "A subsection citation is right when the answer cites that numbered subsection.",
        "Chapter chunks are expected to find the chapter and miss the subsection number.",
        "",
        "| Question | Subsection hit@5 | Subsection cited | Chapter hit@5 | Chapter cited subsection |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            "| {number} | {subsection_hit} | {subsection_cited} | {chapter_hit} | {chapter_cited} |".format(
                **{key: _cell(value) for key, value in row.items()}
            )
        )
    lines.extend(
        [
            "",
            f"Subsection hit rate at 5: {_rate(rows, 'subsection_hit')} of {count}.",
            f"Subsection citations right: {_rate(rows, 'subsection_cited')} of {count}.",
            f"Chapter hit rate at 5: {_rate(rows, 'chapter_hit')} of {count}.",
            f"Chapter citations that name the subsection: {_rate(rows, 'chapter_cited')} of {count}.",
            "",
            "Questions 31 and 35 sit next to other sections that reuse similar numbers.",
            f"Question 31 subsection cited: {_yes(rows, 31, 'subsection_cited')}. Chapter cited subsection: {_yes(rows, 31, 'chapter_cited')}.",
            f"Question 35 subsection cited: {_yes(rows, 35, 'subsection_cited')}. Chapter cited subsection: {_yes(rows, 35, 'chapter_cited')}.",
            "",
        ]
    )
    return "\n".join(lines)


def _cell(value: object) -> object:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    return value


def _rate(rows: list[dict], key: str) -> int:
    return sum(1 for row in rows if row[key])


def _yes(rows: list[dict], number: int, key: str) -> str:
    row = next(item for item in rows if item["number"] == number)
    return "yes" if row[key] else "no"
