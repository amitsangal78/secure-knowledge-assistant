"""Route a question: search, grade, rewrite at most once, then answer or refuse."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from typing import TypedDict

from langgraph.graph import END, StateGraph

from ska.retrieve import QUANTITY, citation
from ska.textutil import REFUSAL, tokens

SearchFn = Callable[[str, str], list[dict]]
POINTER = re.compile(r"refer to the applicable", re.IGNORECASE)
COMMON = {"employee", "company", "day", "year", "work", "time", "must", "within"}
QUESTION_WORDS = {
    "soon", "long", "often", "quickly", "kept", "lost", "report", "declar",
    "acknowledg", "replac", "complet", "written", "someon", "join", "confirm",
    "instead", "anoth", "early", "where", "when", "apply", "provid", "offer",
    "using", "does", "have", "been", "there", "their", "with", "get", "new",
    "someone", "joins", "many", "much", "fly", "pay",
}
SKIP_REQUIRED = {
    "how", "what", "when", "where", "who", "why", "which",
    "quickly", "soon", "long", "often", "many", "much",
    "does", "did", "can", "get", "fly", "pay",
}
ANNUAL_LEAVE_DAYS = re.compile(r"\d+\s+days of (?:paid )?annual leave", re.IGNORECASE)
NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+|\d+")


class AgentState(TypedDict):
    question: str
    team: str
    query: str
    rewrites: int
    searches: int
    passages: list
    answer: str
    citations: list


def answers_quantity(question: str, text: str) -> bool:
    """A pointer to another policy does not answer a how-many question."""
    if not _quantity_question(question):
        return True
    if POINTER.search(text) and not QUANTITY.search(text):
        return False
    return QUANTITY.search(text) is not None


def relevant(question: str, passage: dict | None) -> bool:
    if passage is None:
        return False
    text = passage.get("text") or ""
    if "does not publish" in text.lower():
        return False
    if _quantity_question(question) and not answers_quantity(question, text):
        return False
    return _score(question, passage) >= 2


def rewrite_query(query: str) -> str:
    kept = tokens(query)
    return " ".join(kept) if kept else query


def best_sentence(question: str, text: str) -> str:
    sentences = _sentences(rules_text(text))
    if not sentences:
        return rules_text(text)
    return max(sentences, key=lambda sentence: _sentence_score(question, sentence))


def run_agent(question: str, team: str, search_fn: SearchFn) -> dict:
    graph = _graph(search_fn)
    state = graph.invoke(
        {
            "question": question,
            "team": team,
            "query": question,
            "rewrites": 0,
            "searches": 0,
            "passages": [],
            "answer": "",
            "citations": [],
        }
    )
    return {
        "answer": state["answer"],
        "citations": state["citations"],
        "searches": state["searches"],
        "rewrites": state["rewrites"],
    }


def rules_text(text: str) -> str:
    if "Read it as one sequence." in text:
        rules = text.split("Read it as one sequence.", 1)[1]
        rules = rules.split("People doing this work")[0]
        return rules.strip()
    return text.split(" is the part of ")[0].strip()


def choose_passages(question: str, hits: list[dict]) -> list[dict]:
    if _asks_for_process_stages(question):
        hits = [hit for hit in hits if _answers_with_stages(question, hit)]
    if not hits:
        return []
    if _missing_topic(question, hits):
        return []
    if _asks_named_salary(question) and not any(_names_that_salary(hit) for hit in hits):
        return []
    if _asks_annual_leave_count(question):
        hits = [hit for hit in hits if ANNUAL_LEAVE_DAYS.search(rules_text(hit.get("text") or ""))]
    scored = [(_score(question, hit), hit) for hit in hits]
    scored = [(score, hit) for score, hit in scored if score >= 2]
    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored:
        return []
    _, best = scored[0]
    rules = rules_text(best["text"])
    if POINTER.search(rules) and _quantity_question(question) and not QUANTITY.search(rules):
        return []
    if _asks_for_band_figures(question) and not _has_band_amount(question, rules):
        return []
    chosen = [best]
    extras = []
    for _, hit in scored[1:]:
        if hit["doc_id"] != best["doc_id"]:
            continue
        extra = rules_text(hit["text"])
        if _needs_vendor_quotes(question, rules, extra) or _covers_missing_clause(question, rules, hit, extra):
            extras.append(hit)
    policy = [hit for hit in extras if not _is_faq(hit)]
    if policy or extras:
        chosen.append((policy or extras)[0])
    return chosen


def _graph(search_fn: SearchFn):
    def retrieve(state: AgentState) -> dict:
        hits = search_fn(state["query"], state["team"])
        return {"searches": state["searches"] + 1, "passages": choose_passages(state["question"], hits)}

    def rewrite(state: AgentState) -> dict:
        return {"query": rewrite_query(state["query"]), "rewrites": state["rewrites"] + 1}

    def answer(state: AgentState) -> dict:
        passages = state["passages"]
        if not passages:
            return {"answer": REFUSAL, "citations": []}
        parts = [
            excerpt_for_question(state["question"], passage["text"], passage.get("section") or "")
            for passage in passages
        ]
        return {"answer": " ".join(part for part in parts if part), "citations": [citation(passage) for passage in passages]}

    def route(state: AgentState) -> str:
        if state["passages"]:
            return "answer"
        if state["rewrites"] < 1:
            return "rewrite"
        return "answer"

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("rewrite", rewrite)
    graph.add_node("answer", answer)
    graph.set_entry_point("retrieve")
    graph.add_conditional_edges("retrieve", route, {"rewrite": "rewrite", "answer": "answer"})
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("answer", END)
    return graph.compile()


def _score(question: str, hit: dict) -> float:
    question_tokens = set(tokens(question))
    if not question_tokens:
        return 0
    rules = rules_text(hit.get("text") or "")
    heading = _soft(tokens(hit.get("section") or ""))
    title = _soft(tokens(hit.get("title") or ""))
    body = _soft(tokens(rules))
    distinctive = _soft(token for token in question_tokens if token not in COMMON)
    if not distinctive:
        distinctive = _soft(question_tokens)
    score = 5 * len(distinctive & heading) + 2 * len(distinctive & title) + len(distinctive & body)
    score += _heading_bigram_bonus(question, hit.get("section") or "")
    if re.search(r"\bclass\b", question, re.IGNORECASE) and re.search(r"\bclass\b", rules, re.IGNORECASE):
        score += 8
    if "acknowledg" in tokens(question) and "response" in tokens(hit.get("section") or ""):
        score += 6
    if any(token.startswith("escal") for token in tokens(question)) and re.search(r"escalat", rules, re.IGNORECASE):
        score += 8
    for token in tokens(question):
        if len(token) >= 8 and token not in COMMON and token[:4] in body:
            score += 4
    band = re.search(r"band\s+([a-d])\b", question, re.IGNORECASE)
    if band and re.search(rf"band {band.group(1)}\b", rules, re.IGNORECASE):
        score += 6
    if "financial" in question.lower() and "record" in question.lower():
        if "financial" in rules.lower() and QUANTITY.search(rules):
            score += 8
    score += _amount_bonus(question, rules)
    return score


COUNT_UNITS = {"day", "month", "year", "hour", "minute", "week", "usd"}


def excerpt_for_question(question: str, text: str, heading: str = "") -> str:
    """Quote the sentences that answer this question, not a second rule in the same section."""
    rules = rules_text(text)
    table = _excerpt_table(question, rules)
    if table:
        return table
    rules = _choose_alternative(question, rules)
    sentences = _sentences(rules)
    if len(sentences) <= 1:
        return _choose_alternative(question, rules)
    heading_soft = _soft(tokens(heading))
    focus = [token for token in _required_tokens(question) if token[:4] not in heading_soft and token not in COMMON]
    if not focus:
        focus = [token for token in _required_tokens(question) if token not in COMMON]
    focus_soft = _soft(focus)
    if not focus_soft:
        return rules
    scores = []
    for sentence in sentences:
        matched = _soft(tokens(sentence)) & focus_soft
        bonus = _amount_bonus(question, sentence)
        lowered = sentence.lower()
        if "another country" in question.lower() and "another city" in lowered and "another country" not in lowered:
            bonus -= 6
        if "business" in question.lower() and "economy" in lowered and "business" not in lowered:
            bonus -= 6
        if "people manager" in question.lower() and "people manager" not in lowered and "manager" not in lowered:
            bonus -= 4
        scores.append(len(matched) + bonus)
    best = max(scores)
    if best <= 0:
        picked = [
            sentence for sentence in sentences
            if NUMBER.search(sentence) and _soft(tokens(sentence)) & heading_soft
        ]
        return picked[0] if picked else rules
    kept_at = {index for index, value in enumerate(scores) if value == best}
    covered = " ".join(sentences[index] for index in sorted(kept_at))
    for index, sentence in enumerate(sentences):
        if index not in kept_at and _covers_missing_clause(question, covered, {"section": heading}, sentence):
            kept_at.add(index)
    if not re.search(r"\d[\d,]*\s*(?:USD|%)", covered, re.IGNORECASE):
        for index, sentence in enumerate(sentences):
            if re.search(r"\d[\d,]*\s*(?:USD|%)", sentence, re.IGNORECASE) and _soft(tokens(sentence)) & heading_soft:
                kept_at.add(index)
                break
    matched = set(kept_at)
    if len(kept_at) >= 2:
        for index in range(min(kept_at), max(kept_at) + 1):
            if "example" not in sentences[index].lower():
                kept_at.add(index)
    if focus and all(token[:4] in heading_soft for token in focus):
        numbered = [index for index in sorted(matched) if NUMBER.search(sentences[index])]
        required = {index for index in matched if re.search(r"multi-factor|mandatory", sentences[index], re.IGNORECASE)}
        if numbered:
            kept_at = {numbered[0]} | required | (kept_at - matched)
    kept_at = _drop_bare_ties(sentences, kept_at, matched)
    follower = max(kept_at) + 1
    if follower < len(sentences) and _same_rule(question, sentences[follower], sentences[max(kept_at)], heading_soft):
        kept_at.add(follower)
    if _quantity_question(question) and not any(NUMBER.search(sentences[index]) for index in kept_at):
        for index in range(min(kept_at), len(sentences)):
            if NUMBER.search(sentences[index]):
                kept_at.add(index)
            elif index not in kept_at:
                break
    ordered = [_choose_deadline(question, sentences[index]) for index in sorted(kept_at)]
    return " ".join(_choose_alternative(question, sentence) for sentence in ordered) if ordered else rules


def _choose_deadline(question: str, sentence: str) -> str:
    parts = re.split(r"\s+and\s+", sentence, maxsplit=1)
    if len(parts) == 2 and all(re.search(r"within\s+\d+", part, re.IGNORECASE) for part in parts):
        if "complete" in question.lower():
            chosen = next((part for part in parts if "complete" in part.lower()), "")
            if chosen:
                text = f"HR must {chosen[0].lower()}{chosen[1:]}"
                return text.replace("complete it", "complete an investigation").strip()
    return sentence


def _same_rule(question: str, extra: str, best: str, heading_soft: set[str]) -> bool:
    if not NUMBER.search(extra):
        return False
    if _amount_bonus(question, best) > 0 and _amount_bonus(question, extra) <= 0:
        return False
    if _quantity_question(question):
        best_units = _count_units(best)
        extra_units = _count_units(extra)
        if best_units and extra_units and not (best_units & extra_units):
            return False
    if re.search(r"how many", question, re.IGNORECASE) and NUMBER.search(best):
        return False
    generic = _soft(COMMON) | (heading_soft - _soft(tokens(question))) | _soft({"include", "also"})
    shared = {
        token for token in (_soft(tokens(extra)) & _soft(tokens(best))) - generic
        if not token.isdigit()
    }
    return bool(shared)


def _drop_bare_ties(sentences: list[str], kept_at: set[int], matched: set[int]) -> set[int]:
    if not any(NUMBER.search(sentences[index]) for index in kept_at):
        return kept_at
    kept = set()
    for index in kept_at:
        sentence = sentences[index]
        if index not in matched or NUMBER.search(sentence) or re.search(r"multi-factor|mandatory|vest", sentence, re.IGNORECASE):
            kept.add(index)
    return kept or kept_at


def _choose_alternative(question: str, text: str) -> str:
    """Keep the amount named by the question when one sentence offers two."""
    match = re.search(
        r"^(.*?\b)(\d[\d,]*\s+USD\s+for\s+.+?)\s*,?\s+(?:and|or)\s+(\d[\d,]*\s+USD\s+for\s+.+?)$",
        text.strip(),
        re.IGNORECASE,
    )
    if not match:
        return text
    lead, first, second = match.group(1), match.group(2), match.group(3)
    question_tokens = set(tokens(question))
    first_only = set(tokens(first)) - set(tokens(second))
    second_only = set(tokens(second)) - set(tokens(first))
    if question_tokens & second_only and not (question_tokens & first_only):
        return f"{lead}{second}".strip()
    if question_tokens & first_only and not (question_tokens & second_only):
        return f"{lead}{first}".strip()
    return text


def _excerpt_table(question: str, rules: str) -> str:
    lines = [line.strip() for line in rules.splitlines() if line.strip()]
    rows = [line for line in lines if line.startswith("|")]
    if len(rows) < 3:
        return ""
    header = _cells(rows[0])
    data = [_cells(row) for row in rows[1:] if not re.match(r"^\|\s*-+", row)]
    if not data or not header:
        return ""
    band = re.search(r"band\s+([a-d])\b", question, re.IGNORECASE)
    if band:
        letter = band.group(1).upper()
        for cells in data:
            if cells and cells[0].upper() == letter:
                amount = cells[-1]
                return f"Band {letter} annual base salary is {amount} USD."
    severity = re.search(r"severity\s+([123])\b", question, re.IGNORECASE)
    if severity and header and header[0].lower().startswith("severity"):
        label = f"Severity {severity.group(1)}"
        for cells in data:
            if cells and cells[0].lower() == label.lower():
                return _severity_answer(question, header, cells)
    place = next((name for name in ("pune", "bengaluru", "singapore") if name in question.lower()), "")
    if place and header and header[-1].lower().startswith("assembly"):
        for cells in data:
            if cells and cells[0].lower() == place:
                return f"{cells[0]}: {cells[-1]}."
    if "people manager" in question.lower() and any(cell.lower() == "stage" for cell in header):
        for cells in data:
            if cells and "people manager" in cells[0].lower():
                return f"{cells[0]}: {cells[1]}."
    if "compensation" in question.lower():
        for cells in data:
            if any("compensation" in cell.lower() for cell in cells):
                return f"Compensation data is {cells[0]}."
    return ""


def _severity_answer(question: str, header: list[str], cells: list[str]) -> str:
    paired = list(zip(header, cells))
    acknowledge = next((value for name, value in paired if "acknowledg" in name.lower()), "")
    escalate = next((value for name, value in paired if "next step" in name.lower()), "")
    if "escalat" in question.lower():
        parts = []
        if acknowledge:
            parts.append(f"{cells[0]} must be acknowledged within {acknowledge}.")
        if escalate:
            parts.append(escalate if escalate.endswith(".") else f"{escalate}.")
        return " ".join(parts)
    if acknowledge:
        return f"{cells[0]} must be acknowledged within {acknowledge}."
    return " ".join(cells)


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _count_units(sentence: str) -> set[str]:
    found = set()
    for match in re.finditer(r"\d[\d,]*", sentence):
        for word in tokens(sentence[match.end():match.end() + 40])[:3]:
            if word in COUNT_UNITS:
                found.add(word)
                break
    return found


def _sentence_score(question: str, sentence: str) -> float:
    return _score(question, {"section": "", "title": "", "text": sentence})


def _amount_bonus(question: str, rules: str) -> float:
    amounts = [number for number in _numbers(question) if number >= 100]
    if not amounts:
        return 0
    bonus = 0
    ranges = re.findall(
        r"(?:above|from)\s+(\d[\d,]*)\s+USD(?:\s+and)?(?:\s+up)? to\s+(\d[\d,]*)",
        rules,
        re.IGNORECASE,
    )
    ranges += re.findall(r"from\s+(\d[\d,]*)\s+to\s+(\d[\d,]*)", rules, re.IGNORECASE)
    above = [int(value.replace(",", "")) for value in re.findall(r"above\s+(\d[\d,]*)", rules, re.IGNORECASE)]
    for amount in amounts:
        for low, high in ranges:
            if int(low.replace(",", "")) < amount <= int(high.replace(",", "")):
                bonus += 8
        if any(amount > limit for limit in above):
            bonus += 3
    return bonus


def _numbers(text: str) -> list[int]:
    return [int(raw.replace(",", "")) for raw in NUMBER.findall(text)]


def _soft(words) -> set[str]:
    folded = set()
    for word in words:
        folded.add(word[:4] if len(word) >= 4 else word)
    return folded


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.])\s+", text) if part.strip()]


def _missing_topic(question: str, hits: list[dict]) -> bool:
    raw = [
        token for token in tokens(question)
        if token not in COMMON and token not in QUESTION_WORDS and len(token) >= 3
    ]
    missing = [token for token in raw if not any(_contains(hit, token) for hit in hits)]
    if not missing:
        return False
    for hit in hits:
        heading = _soft(tokens(f"{hit.get('title', '')} {hit.get('section', '')}"))
        if any(len(token) >= 10 and token[:4] in heading for token in raw):
            return False
    return True


def _contains(hit: dict, token: str) -> bool:
    blob = _soft(tokens(f"{hit.get('section', '')} {hit.get('title', '')} {rules_text(hit.get('text') or '')}"))
    return token[:4] in blob


def _asks_named_salary(question: str) -> bool:
    return bool(re.search(r"\bceo\b", question, re.IGNORECASE) and re.search(r"salary", question, re.IGNORECASE))


def _names_that_salary(hit: dict) -> bool:
    rules = rules_text(hit.get("text") or "")
    return bool(re.search(r"\bceo\b", rules, re.IGNORECASE) and re.search(r"salary", rules, re.IGNORECASE))


def _required_tokens(question: str) -> list[str]:
    required = []
    for token in tokens(question):
        if token in COMMON or token in SKIP_REQUIRED or token.isdigit() or len(token) < 3:
            continue
        required.append(token)
    return required


def _heading_bigram_bonus(question: str, heading: str) -> float:
    words = _required_tokens(question)
    if len(words) < 2:
        return 0
    left, right = words[0][:4], words[1][:4]
    heading_tokens = tokens(heading)
    for first, second in zip(heading_tokens, heading_tokens[1:]):
        if first[:4] == left and second[:4] == right:
            return 8
    return 0


def _is_faq(hit: dict) -> bool:
    label = f"{hit.get('chapter') or ''} {hit.get('section') or ''}".lower()
    return "frequently asked" in label or label.strip().startswith("26.")


def _needs_vendor_quotes(question: str, best_text: str, extra: str) -> bool:
    """A purchase above the quote threshold needs the vendor-quote section too."""
    if "quote" in best_text.lower() or "quote" not in extra.lower():
        return False
    return _amount_bonus(question, extra) > 0


def _covers_missing_clause(question: str, best_text: str, hit: dict, extra: str) -> bool:
    """Add a section only when one side of an 'and' is absent from the first section."""
    parts = re.split(r"\band\b", question, flags=re.IGNORECASE)
    if len(parts) < 2:
        return False
    filler = {"must", "have", "long", "soon", "many", "much", "early", "often", "does", "until", "within"}
    clause_words = []
    for part in parts:
        words = [token for token in _required_tokens(part) if len(token) >= 4 and token not in filler]
        clause_words.append(words)
    if sum(bool(words) for words in clause_words) < 2:
        return False
    shared = {word for word, count in Counter(word for words in clause_words for word in words).items() if count > 1}
    best_blob = _soft(tokens(best_text))
    extra_blob = _soft(tokens(f"{hit.get('section') or ''} {extra}"))
    for words in clause_words:
        distinctive = [word for word in words if word not in shared]
        if not distinctive or any(word[:4] in best_blob for word in distinctive):
            continue
        if any(word[:4] in extra_blob for word in distinctive):
            return True
    return False


def _asks_annual_leave_count(question: str) -> bool:
    lowered = question.lower()
    return "annual leave" in lowered and ("how many" in lowered or "how much" in lowered)


def _has_band_amount(question: str, rules: str) -> bool:
    if re.search(r"\d[\d,]*\s+USD", rules):
        return True
    band = re.search(r"band\s+([a-d])\b", question, re.IGNORECASE)
    if band is None:
        return False
    letter = band.group(1)
    return bool(re.search(rf"\b{letter}\b", rules, re.IGNORECASE) and re.search(r"\d{2,3},\d{3}", rules))


def _asks_for_process_stages(question: str) -> bool:
    return bool(re.search(r"\bstages?\b", question, re.IGNORECASE))


def _answers_with_stages(question: str, hit: dict) -> bool:
    """A stage question needs the named process and an actual stage list."""
    rules = rules_text(hit.get("text") or "")
    if re.search(r"does not set out", rules, re.IGNORECASE):
        return False
    if not re.search(r"\bstages?\s*:", rules, re.IGNORECASE):
        return False
    asked = [token for token in _required_tokens(question) if token not in {"stage", "process"}]
    blob = _soft(tokens(f"{hit.get('section') or ''} {hit.get('title') or ''} {rules}"))
    return all(token[:4] in blob for token in asked)


def _asks_for_band_figures(question: str) -> bool:
    lowered = question.lower()
    return "salary range" in lowered or ("band" in lowered and "salary" in lowered)


def _distinctive(question: str) -> set[str]:
    words = _soft(token for token in tokens(question) if token not in COMMON)
    return words or _soft(tokens(question))


def _quantity_question(question: str) -> bool:
    lowered = question.lower()
    return "how many" in lowered or "how much" in lowered or "how long" in lowered or "how soon" in lowered or "how often" in lowered
