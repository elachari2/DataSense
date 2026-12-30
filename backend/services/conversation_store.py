"""PostgreSQL persistence for conversational sessions and follow-up history."""

from __future__ import annotations

import json
import re
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import text

from src.db import get_engine

CONV_SCHEMA = "user_datasets"
CONV_TABLE = "conversations"
MSG_TABLE = "conversation_messages"
_CONV_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def ensure_conversation_tables(connection) -> None:
    """Create conversation and message tables if absent (non-destructive)."""
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {CONV_SCHEMA}"))
    connection.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {CONV_SCHEMA}.{CONV_TABLE} (
                conversation_id VARCHAR(32) PRIMARY KEY,
                owner_id VARCHAR(32),
                dataset_scope TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )
    connection.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {CONV_SCHEMA}.{MSG_TABLE} (
                message_id BIGSERIAL PRIMARY KEY,
                conversation_id VARCHAR(32) NOT NULL
                    REFERENCES {CONV_SCHEMA}.{CONV_TABLE}(conversation_id)
                    ON DELETE CASCADE,
                role VARCHAR(16) NOT NULL,
                content TEXT NOT NULL,
                payload JSONB NOT NULL DEFAULT '{{}}'::jsonb,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    )


def _validate_conv_id(conversation_id: str) -> str:
    if not isinstance(conversation_id, str) or not _CONV_ID_RE.fullmatch(conversation_id.strip()):
        raise ValueError("Identifiant de conversation invalide.")
    return conversation_id.strip()


def _assert_conv_access(
    conv_row: dict[str, Any],
    *,
    owner_id: Optional[str],
    is_admin: bool = False,
) -> None:
    conv_owner = conv_row.get("owner_id")
    if not conv_owner:
        return
    if is_admin:
        return
    if owner_id is None or str(conv_owner) != str(owner_id):
        raise PermissionError("Accès refusé à cette conversation.")


def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    for key in ("created_at", "updated_at"):
        val = out.get(key)
        if hasattr(val, "isoformat"):
            out[key] = val.isoformat()
    if "payload" in out and isinstance(out["payload"], str):
        try:
            out["payload"] = json.loads(out["payload"])
        except ValueError:
            out["payload"] = {}
    return out


def create_conversation(
    dataset_scope: str,
    title: str,
    *,
    owner_id: Optional[str] = None,
) -> dict[str, Any]:
    """Create a new isolated conversation thread."""
    conv_id = uuid4().hex
    clean_title = " ".join((title or "Nouvelle analyse").split())[:120] or "Nouvelle analyse"
    engine = get_engine()
    with engine.begin() as connection:
        ensure_conversation_tables(connection)
        row = connection.execute(
            text(
                f"""
                INSERT INTO {CONV_SCHEMA}.{CONV_TABLE}
                    (conversation_id, owner_id, dataset_scope, title)
                VALUES
                    (:cid, :owner_id, :scope, :title)
                RETURNING *
                """
            ),
            {
                "cid": conv_id,
                "owner_id": owner_id,
                "scope": dataset_scope,
                "title": clean_title,
            },
        ).mappings().one()
    return _serialize_row(dict(row))


def list_conversations(
    *,
    owner_id: Optional[str] = None,
    dataset_scope: Optional[str] = None,
) -> list[dict[str, Any]]:
    """List conversations belonging strictly to the caller's ownership scope."""
    engine = get_engine()
    with engine.begin() as connection:
        ensure_conversation_tables(connection)
        filters = []
        params: dict[str, Any] = {}
        if owner_id is not None:
            filters.append("c.owner_id = :owner_id")
            params["owner_id"] = owner_id
        else:
            filters.append("c.owner_id IS NULL")
        if dataset_scope:
            filters.append("c.dataset_scope = :scope")
            params["scope"] = dataset_scope
        where_sql = "WHERE " + " AND ".join(filters)
        rows = connection.execute(
            text(
                f"""
                SELECT
                    c.*,
                    (SELECT COUNT(*) FROM {CONV_SCHEMA}.{MSG_TABLE} m WHERE m.conversation_id = c.conversation_id) AS message_count
                FROM {CONV_SCHEMA}.{CONV_TABLE} c
                {where_sql}
                ORDER BY c.updated_at DESC
                LIMIT 50
                """
            ),
            params,
        ).mappings().all()
    return [_serialize_row(dict(r)) for r in rows]


def get_conversation(
    conversation_id: str,
    *,
    owner_id: Optional[str] = None,
    is_admin: bool = False,
) -> Optional[dict[str, Any]]:
    """Return a conversation with its messages after enforcing ownership."""
    clean_id = _validate_conv_id(conversation_id)
    engine = get_engine()
    with engine.begin() as connection:
        ensure_conversation_tables(connection)
        conv = connection.execute(
            text(
                f"SELECT * FROM {CONV_SCHEMA}.{CONV_TABLE} WHERE conversation_id = :cid LIMIT 1"
            ),
            {"cid": clean_id},
        ).mappings().first()
        if conv is None:
            return None
        conv_dict = _serialize_row(dict(conv))
        _assert_conv_access(conv_dict, owner_id=owner_id, is_admin=is_admin)

        msgs = connection.execute(
            text(
                f"""
                SELECT message_id, conversation_id, role, content, payload, created_at
                FROM {CONV_SCHEMA}.{MSG_TABLE}
                WHERE conversation_id = :cid
                ORDER BY message_id ASC
                """
            ),
            {"cid": clean_id},
        ).mappings().all()
    conv_dict["messages"] = [_serialize_row(dict(m)) for m in msgs]
    return conv_dict


def append_message(
    conversation_id: str,
    role: str,
    content: str,
    payload: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Append a user or assistant turn to a conversation and touch updated_at."""
    clean_id = _validate_conv_id(conversation_id)
    if role not in {"user", "assistant"}:
        raise ValueError("Rôle de message invalide.")
    engine = get_engine()
    with engine.begin() as connection:
        ensure_conversation_tables(connection)
        msg_row = connection.execute(
            text(
                f"""
                INSERT INTO {CONV_SCHEMA}.{MSG_TABLE}
                    (conversation_id, role, content, payload)
                VALUES
                    (:cid, :role, :content, CAST(:payload AS JSONB))
                RETURNING *
                """
            ),
            {
                "cid": clean_id,
                "role": role,
                "content": str(content),
                "payload": json.dumps(payload or {}, ensure_ascii=False, default=str),
            },
        ).mappings().one()
        connection.execute(
            text(
                f"""
                UPDATE {CONV_SCHEMA}.{CONV_TABLE}
                SET updated_at = CURRENT_TIMESTAMP
                WHERE conversation_id = :cid
                """
            ),
            {"cid": clean_id},
        )
    return _serialize_row(dict(msg_row))


def get_recent_history(conversation_id: str, limit: int = 6) -> list[dict[str, Any]]:
    """Return the most recent messages for conversation context continuity."""
    clean_id = _validate_conv_id(conversation_id)
    engine = get_engine()
    with engine.begin() as connection:
        ensure_conversation_tables(connection)
        rows = connection.execute(
            text(
                f"""
                SELECT role, content, payload, created_at
                FROM {CONV_SCHEMA}.{MSG_TABLE}
                WHERE conversation_id = :cid
                ORDER BY message_id DESC
                LIMIT :lim
                """
            ),
            {"cid": clean_id, "lim": max(1, limit)},
        ).mappings().all()
    items = [_serialize_row(dict(r)) for r in rows]
    items.reverse()
    return items


def delete_conversation(
    conversation_id: str,
    *,
    owner_id: Optional[str] = None,
    is_admin: bool = False,
) -> bool:
    """Delete a conversation if the caller owns it."""
    clean_id = _validate_conv_id(conversation_id)
    engine = get_engine()
    with engine.begin() as connection:
        ensure_conversation_tables(connection)
        conv = connection.execute(
            text(
                f"SELECT * FROM {CONV_SCHEMA}.{CONV_TABLE} WHERE conversation_id = :cid LIMIT 1"
            ),
            {"cid": clean_id},
        ).mappings().first()
        if conv is None:
            return False
        _assert_conv_access(dict(conv), owner_id=owner_id, is_admin=is_admin)
        connection.execute(
            text(f"DELETE FROM {CONV_SCHEMA}.{CONV_TABLE} WHERE conversation_id = :cid"),
            {"cid": clean_id},
        )
    return True
