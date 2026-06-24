from __future__ import annotations

import json
import sqlite3
from typing import Any


def _extract_admin_recipient(assertion: dict[str, Any]) -> dict[str, Any]:
    admin_recipient = assertion.get("admin_recipient", {})
    if isinstance(admin_recipient, dict):
        return admin_recipient
    return {}


def _extract_search(assertion: dict[str, Any]) -> dict[str, Any]:
    search = assertion.get("search", {})
    if isinstance(search, dict):
        return search
    return {}


def _row_to_assertion_record(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None

    result = dict(row)
    if result.get("assertion_data"):
        try:
            result["assertion_data"] = json.loads(result["assertion_data"])
        except Exception:
            pass
    return result


def build_registry_record(
    assertion_id: str,
    assertion: dict[str, Any],
    private_recipient: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the SQLite registry row for a public Open Badges assertion."""

    admin_recipient = _extract_admin_recipient(assertion)
    private_recipient = private_recipient if isinstance(private_recipient, dict) else {}
    search = _extract_search(assertion)
    return {
        "assertion_id": assertion_id,
        "assertion_data": assertion,
        "issued_on": assertion.get("issuedOn"),
        "name": private_recipient.get("name") or admin_recipient.get("name"),
        "email": private_recipient.get("email") or admin_recipient.get("email"),
        "name_hash": search.get("name_hash"),
        "email_hash": search.get("email_hash"),
    }


def add_assertion(conn: sqlite3.Connection, assertion_data: dict[str, Any]) -> int:
    """Insert a new assertion registry row using an existing connection."""

    cursor = conn.execute(
        '''
        INSERT INTO assertions (assertion_id, assertion_data, issued_on, name, email, name_hash, email_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''',
        (
            assertion_data.get("assertion_id"),
            json.dumps(assertion_data.get("assertion_data", {}), ensure_ascii=False),
            assertion_data.get("issued_on"),
            assertion_data.get("name"),
            assertion_data.get("email"),
            assertion_data.get("name_hash"),
            assertion_data.get("email_hash"),
        ),
    )
    return cursor.lastrowid


def upsert_assertion(conn: sqlite3.Connection, assertion_data: dict[str, Any]) -> int:
    """Insert or update an assertion registry row using an existing connection."""

    cursor = conn.execute(
        '''
        INSERT INTO assertions (assertion_id, assertion_data, issued_on, name, email, name_hash, email_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(assertion_id) DO UPDATE SET
            assertion_data = excluded.assertion_data,
            issued_on = excluded.issued_on,
            name = COALESCE(excluded.name, assertions.name),
            email = COALESCE(excluded.email, assertions.email),
            name_hash = excluded.name_hash,
            email_hash = excluded.email_hash
        ''',
        (
            assertion_data.get("assertion_id"),
            json.dumps(assertion_data.get("assertion_data", {}), ensure_ascii=False),
            assertion_data.get("issued_on"),
            assertion_data.get("name"),
            assertion_data.get("email"),
            assertion_data.get("name_hash"),
            assertion_data.get("email_hash"),
        ),
    )
    return cursor.lastrowid


def get_assertion_by_id(conn: sqlite3.Connection, assertion_id: str) -> dict[str, Any] | None:
    """Fetch an assertion registry row by assertion id."""

    cursor = conn.execute(
        '''
        SELECT * FROM assertions WHERE assertion_id = ?
        ''',
        (assertion_id,),
    )
    return _row_to_assertion_record(cursor.fetchone())


def _get_assertions_by_column(conn: sqlite3.Connection, column: str, value: str) -> list[dict[str, Any]]:
    cursor = conn.execute(f"SELECT assertion_id FROM assertions WHERE {column} = ?", (value,))
    return [
        record
        for row in cursor.fetchall()
        if (record := get_assertion_by_id(conn, dict(row)["assertion_id"])) is not None
    ]


def get_assertions_by_email(conn: sqlite3.Connection, email: str) -> list[dict[str, Any]]:
    return _get_assertions_by_column(conn, "email", email)


def get_assertions_by_name(conn: sqlite3.Connection, name: str) -> list[dict[str, Any]]:
    return _get_assertions_by_column(conn, "name", name)


def get_assertions_by_email_hash(conn: sqlite3.Connection, email_hash: str) -> list[dict[str, Any]]:
    return _get_assertions_by_column(conn, "email_hash", email_hash)


def get_assertions_by_name_hash(conn: sqlite3.Connection, name_hash: str) -> list[dict[str, Any]]:
    return _get_assertions_by_column(conn, "name_hash", name_hash)


def update_assertion(conn: sqlite3.Connection, assertion_id: str, assertion_data: dict[str, Any]) -> bool:
    """Update an assertion registry row using an existing connection."""

    result = conn.execute(
        '''
        UPDATE assertions
        SET assertion_data = ?, issued_on = ?, name = ?, email = ?, name_hash = ?, email_hash = ?
        WHERE assertion_id = ?
        ''',
        (
            json.dumps(assertion_data.get("assertion_data", {}), ensure_ascii=False),
            assertion_data.get("issued_on"),
            assertion_data.get("name"),
            assertion_data.get("email"),
            assertion_data.get("name_hash"),
            assertion_data.get("email_hash"),
            assertion_id,
        ),
    )
    return result.rowcount > 0


def delete_assertion(conn: sqlite3.Connection, assertion_id: str) -> bool:
    """Delete an assertion registry row using an existing connection."""

    result = conn.execute("DELETE FROM assertions WHERE assertion_id = ?", (assertion_id,))
    return result.rowcount > 0


def get_all_assertions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Fetch all assertion registry rows newest first."""

    cursor = conn.execute("SELECT assertion_id FROM assertions ORDER BY issued_on DESC, assertion_id DESC")
    return [
        record
        for row in cursor.fetchall()
        if (record := get_assertion_by_id(conn, dict(row)["assertion_id"])) is not None
    ]