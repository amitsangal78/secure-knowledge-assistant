"""One audit row per external call. The raw key and restricted text are not stored."""

from __future__ import annotations

import psycopg


def write_audit(
    connection: psycopg.Connection,
    *,
    team: str | None,
    tool: str,
    query: str | None,
    outcome: str,
) -> None:
    connection.execute(
        """
        INSERT INTO audit_events (team, tool, query, outcome)
        VALUES (%s, %s, %s, %s)
        """,
        (team, tool, query, outcome),
    )
    connection.commit()
