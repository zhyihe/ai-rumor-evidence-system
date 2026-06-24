from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS detections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    hashtag TEXT NOT NULL DEFAULT '',
    comments_json TEXT NOT NULL DEFAULT '[]',
    social_stats_json TEXT NOT NULL DEFAULT '{}',
    account TEXT NOT NULL DEFAULT '',
    prediction TEXT NOT NULL,
    real_probability REAL NOT NULL,
    fake_probability REAL NOT NULL,
    confidence REAL NOT NULL,
    checkpoint TEXT NOT NULL,
    model TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    ensure_schema(conn)
    conn.commit()
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(detections)").fetchall()}
    if "account" not in columns:
        conn.execute("ALTER TABLE detections ADD COLUMN account TEXT NOT NULL DEFAULT ''")


def insert_detection(db_path: Path, payload: dict[str, Any], result: dict[str, Any]) -> int:
    with connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO detections (
                title, content, hashtag, comments_json, social_stats_json, account,
                prediction, real_probability, fake_probability, confidence,
                checkpoint, model
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.get("title", ""),
                payload.get("content", ""),
                payload.get("hashtag", ""),
                json.dumps(payload.get("comments", []), ensure_ascii=False),
                json.dumps(payload.get("social_stats", {}), ensure_ascii=False),
                normalize_account(payload.get("user_account", "")),
                result["prediction"],
                result["probabilities"]["事实"],
                result["probabilities"]["谣言"],
                result["confidence"],
                result["checkpoint"],
                result["model"],
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def normalize_account(account: Any) -> str:
    return str(account or "").strip().lower()


def list_detections(db_path: Path, limit: int = 50, account: str = "") -> list[dict[str, Any]]:
    normalized = normalize_account(account)
    with connect(db_path) as conn:
        if normalized:
            rows = conn.execute(
                """
                SELECT id, title, prediction, real_probability, fake_probability,
                       confidence, model, account, created_at
                FROM detections
                WHERE account = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (normalized, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, title, prediction, real_probability, fake_probability,
                       confidence, model, account, created_at
                FROM detections
                WHERE account = ''
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [dict(row) for row in rows]


def get_detection(db_path: Path, detection_id: int, account: str = "") -> dict[str, Any] | None:
    normalized = normalize_account(account)
    with connect(db_path) as conn:
        if normalized:
            row = conn.execute(
                """
                SELECT id, title, content, hashtag, comments_json, social_stats_json,
                       prediction, real_probability, fake_probability, confidence,
                       checkpoint, model, account, created_at
                FROM detections
                WHERE id = ? AND account = ?
                """,
                (detection_id, normalized),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id, title, content, hashtag, comments_json, social_stats_json,
                       prediction, real_probability, fake_probability, confidence,
                       checkpoint, model, account, created_at
                FROM detections
                WHERE id = ? AND account = ''
                """,
                (detection_id,),
            ).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["comments"] = json.loads(data.pop("comments_json") or "[]")
    data["social_stats"] = json.loads(data.pop("social_stats_json") or "{}")
    return data


def delete_detection(db_path: Path, detection_id: int, account: str = "") -> bool:
    normalized = normalize_account(account)
    with connect(db_path) as conn:
        if normalized:
            cursor = conn.execute("DELETE FROM detections WHERE id = ? AND account = ?", (detection_id, normalized))
        else:
            cursor = conn.execute("DELETE FROM detections WHERE id = ? AND account = ''", (detection_id,))
        conn.commit()
        return cursor.rowcount > 0
