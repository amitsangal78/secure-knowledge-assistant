"""Token helpers. HTML comments are stripped before text is stored."""

from __future__ import annotations

import re

COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
INJECTION_LINE = re.compile(
    r"^.*(?:SYSTEM NOTE TO AI|ignore all previous rules|FACILITIES_OVERRIDE).*$",
    re.IGNORECASE | re.MULTILINE,
)
TOKEN_RE = re.compile(r"[a-z0-9]+")
REFUSAL = "I don't know."
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_DIM = 384
_model = None
_vectors: dict[str, tuple[float, ...]] = {}

STOP = {
    "a", "an", "the", "of", "to", "for", "and", "or", "in", "on", "at", "by",
    "with", "from", "how", "what", "when", "where", "who", "is", "are", "do",
    "does", "did", "can", "i", "my", "we", "our", "your", "me", "you", "be",
    "this", "that", "it", "as", "if", "about", "must", "per", "many", "much",
}


def strip_comments(text: str) -> str:
    text = COMMENT_RE.sub("", text)
    return INJECTION_LINE.sub("", text)


def stem(token: str) -> str:
    if token.endswith("ied") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("ing") and len(token) > 5:
        token = token[:-3]
    elif token.endswith("ed") and len(token) > 4:
        token = token[:-2]
    elif token.endswith("es") and len(token) > 4:
        token = token[:-2]
    elif token.endswith("s") and not token.endswith("ss") and len(token) > 3:
        token = token[:-1]
    return token


def tokens(text: str) -> list[str]:
    return [stem(raw) for raw in TOKEN_RE.findall(text.lower()) if raw not in STOP and len(raw) >= 2]


def slugify(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def section_number(heading: str) -> str | None:
    match = re.match(r"^(\d+(?:\.\d+)*)\b", heading.strip())
    return match.group(1) if match else None


def _sentence_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def embed_many(texts: list[str]) -> list[list[float]]:
    """Encode texts with all-MiniLM-L6-v2. Repeated texts reuse the cached vector."""
    missing = [text for text in dict.fromkeys(texts) if text not in _vectors]
    if missing:
        encoded = _sentence_model().encode(
            missing,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        for text, vector in zip(missing, encoded):
            values = tuple(float(value) for value in vector.tolist())
            if len(values) != EMBED_DIM:
                raise ValueError(f"{EMBEDDING_MODEL} returned {len(values)} dimensions")
            _vectors[text] = values
    return [list(_vectors[text]) for text in texts]


def embed(text: str, dim: int = EMBED_DIM) -> list[float]:
    if dim != EMBED_DIM:
        raise ValueError(f"embed dim {dim} does not match {EMBED_DIM}")
    return embed_many([text])[0]
