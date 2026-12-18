"""Memory in SQLite. Two separate things:

* user preferences (long-term, by user_id): reply language, usual district, clothing size;
* conversation threads (short-term, by thread_id): the messages of one chat, so it continues after a restart.

The program passes user_id and thread_id. The model never chooses them. All SQL is parameterised.
The database file is outputs/shopbuddy.sqlite3 (change with the SHOPBUDDY_DB environment variable).
"""
import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from data_store import all_districts

DEFAULT_DB = Path(__file__).resolve().parents[1] / "outputs" / "shopbuddy.sqlite3"
ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
ALLOWED_KEYS = ("language", "district", "clothing_size")
LANGUAGES = ("en", "ru", "kk")
SIZES = ("XS", "S", "M", "L", "XL", "XXL")
KEEP_TURNS = 8                    # a saved thread keeps the last 8 user messages and everything after them


def _connect(db_path=None):
    path = Path(db_path or os.environ.get("SHOPBUDDY_DB") or DEFAULT_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE IF NOT EXISTS preferences (user_id TEXT, key TEXT, value TEXT, updated_at TEXT, "
                "PRIMARY KEY (user_id, key))")
    con.execute("CREATE TABLE IF NOT EXISTS threads (thread_id TEXT PRIMARY KEY, user_id TEXT, messages TEXT, "
                "updated_at TEXT)")
    return con


def _stamp() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- user preferences

def save_user_preference(user_id: str, key: str, value: str, db_path=None) -> dict:
    """Saves one allowed preference. The user_id is filled in by the PROGRAM (it is not a model argument)."""
    if not isinstance(user_id, str) or not ID_PATTERN.match(user_id):
        return {"saved": False, "error": "invalid user_id"}
    if key not in ALLOWED_KEYS:
        return {"saved": False, "error": f"key must be one of: {', '.join(ALLOWED_KEYS)}"}
    if not isinstance(value, str) or not value.strip():
        return {"saved": False, "error": "value must be a non-empty string"}
    value = value.strip()
    if key == "language":
        value = value.lower()
        if value not in LANGUAGES:
            return {"saved": False, "error": f"language must be one of: {', '.join(LANGUAGES)}"}
    elif key == "clothing_size":
        value = value.upper()
        if value not in SIZES:
            return {"saved": False, "error": f"clothing_size must be one of: {', '.join(SIZES)}"}
    else:                                                       # district
        known = {d.lower(): d for d in all_districts()}
        if value.lower() not in known:
            return {"saved": False, "error": f"unknown district; known: {', '.join(all_districts())}"}
        value = known[value.lower()]
    with _connect(db_path) as con:
        con.execute("INSERT INTO preferences VALUES (?, ?, ?, ?) ON CONFLICT(user_id, key) "
                    "DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                    (user_id, key, value, _stamp()))
    return {"saved": True, "key": key, "value": value}


def get_preferences(user_id: str, db_path=None) -> dict:
    if not isinstance(user_id, str) or not ID_PATTERN.match(user_id):
        return {}
    with _connect(db_path) as con:
        rows = con.execute("SELECT key, value FROM preferences WHERE user_id = ?", (user_id,)).fetchall()
    return dict(rows)


# ---------------------------------------------------------------- conversation threads

def _to_dict(message) -> dict:
    kind = type(message).__name__
    data = {"type": kind, "content": message.content if isinstance(message.content, str) else json.dumps(message.content)}
    if kind == "AIMessage":
        data["tool_calls"] = [{"name": c["name"], "args": c["args"], "id": c["id"]} for c in (message.tool_calls or [])]
    if kind == "ToolMessage":
        data["tool_call_id"] = message.tool_call_id
    return data


def _from_dict(data: dict):
    kind, content = data["type"], data["content"]
    if kind == "HumanMessage":
        return HumanMessage(content=content)
    if kind == "SystemMessage":
        return SystemMessage(content=content)
    if kind == "ToolMessage":
        return ToolMessage(content=content, tool_call_id=data["tool_call_id"])
    return AIMessage(content=content, tool_calls=data.get("tool_calls", []))


def trim_messages(messages: list, keep_turns: int = KEEP_TURNS) -> list:
    """Keeps the last `keep_turns` user turns. Whole turns only, so a tool result never loses its tool call."""
    starts = [i for i, m in enumerate(messages) if isinstance(m, HumanMessage)]
    return list(messages) if len(starts) <= keep_turns else list(messages[starts[-keep_turns]:])


def save_thread(thread_id: str, user_id: str, messages: list, db_path=None) -> None:
    if not ID_PATTERN.match(thread_id):
        raise ValueError("invalid thread_id")
    body = [m for i, m in enumerate(messages) if not (i == 0 and isinstance(m, SystemMessage))]  # rebuilt every turn
    text = json.dumps([_to_dict(m) for m in trim_messages(body)], ensure_ascii=False)
    with _connect(db_path) as con:
        con.execute("INSERT INTO threads VALUES (?, ?, ?, ?) ON CONFLICT(thread_id) "
                    "DO UPDATE SET messages = excluded.messages, updated_at = excluded.updated_at",
                    (thread_id, user_id, text, _stamp()))


def load_thread(thread_id: str, user_id: str, db_path=None):
    """Saved messages; [] for a new thread; None if the thread belongs to another user."""
    with _connect(db_path) as con:
        row = con.execute("SELECT user_id, messages FROM threads WHERE thread_id = ?", (thread_id,)).fetchone()
    if row is None:
        return []
    return [_from_dict(d) for d in json.loads(row[1])] if row[0] == user_id else None
