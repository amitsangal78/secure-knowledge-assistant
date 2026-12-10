"""API keys. The raw key is hashed before it is stored or compared."""

from __future__ import annotations

from dataclasses import dataclass

VISIBLE = {
    "hr": frozenset({"hr", "all"}),
    "finance": frozenset({"finance", "all"}),
    "general": frozenset({"all"}),
}

SEED_KEYS = (
    ("hr_key", "hr", "active"),
    ("finance_key", "finance", "active"),
    ("general_key", "general", "active"),
    ("revoked_key", "hr", "revoked"),
)


@dataclass(frozen=True)
class Identity:
    team: str


def hash_key(raw: str) -> str:
    import hashlib
    return hashlib.sha256(raw.encode()).hexdigest()


KEY_TABLE = {
    hash_key(name): (team, status) for name, team, status in SEED_KEYS
}


def visible_teams(team: str) -> frozenset[str]:
    return VISIBLE[team]


def authenticate(raw: str | None) -> Identity | None:
    if not raw or not raw.strip():
        return None
    record = KEY_TABLE.get(hash_key(raw.strip()))
    if record is None or record[1] != "active":
        return None
    return Identity(team=record[0])
