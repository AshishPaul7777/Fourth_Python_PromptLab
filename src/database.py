from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class DatabaseManager:
    def __init__(self, database_path: str) -> None:
        self.database_path = database_path
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS prompt_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    technique TEXT NOT NULL,
                    user_input TEXT NOT NULL,
                    prompt_text TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    input_tokens INTEGER NOT NULL DEFAULT 0,
                    output_tokens INTEGER NOT NULL DEFAULT 0,
                    latency_ms INTEGER NOT NULL DEFAULT 0,
                    user_rating INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS faq_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    source_excerpt TEXT NOT NULL,
                    input_tokens INTEGER NOT NULL DEFAULT 0,
                    output_tokens INTEGER NOT NULL DEFAULT 0,
                    latency_ms INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.commit()

        # Lightweight migration support for existing DB files created before new columns.
        self._ensure_column_exists("prompt_runs", "user_rating", "INTEGER")

    def _ensure_column_exists(self, table_name: str, column_name: str, column_type: str) -> None:
        with self._connect() as connection:
            current_columns = {
                row["name"]
                for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
            }
            if column_name not in current_columns:
                connection.execute(
                    f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"
                )
                connection.commit()

    def insert_prompt_run(self, record: dict[str, Any]) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO prompt_runs (
                    technique,
                    user_input,
                    prompt_text,
                    response_text,
                    input_tokens,
                    output_tokens,
                    latency_ms,
                    user_rating
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["technique"],
                    record["user_input"],
                    record["prompt_text"],
                    record["response_text"],
                    record["input_tokens"],
                    record["output_tokens"],
                    record["latency_ms"],
                    record.get("user_rating"),
                ),
            )
            connection.commit()
            return int(cursor.lastrowid)

    def insert_faq_message(self, record: dict[str, Any]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO faq_messages (
                    question,
                    response_text,
                    source_excerpt,
                    input_tokens,
                    output_tokens,
                    latency_ms
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record["question"],
                    record["response_text"],
                    record["source_excerpt"],
                    record["input_tokens"],
                    record["output_tokens"],
                    record["latency_ms"],
                ),
            )
            connection.commit()

    def update_prompt_run_rating(self, run_id: int, rating: int) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE prompt_runs
                SET user_rating = ?
                WHERE id = ?
                """,
                (rating, run_id),
            )
            connection.commit()

    def fetch_prompt_runs(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    id,
                    technique,
                    user_input,
                    prompt_text,
                    response_text,
                    input_tokens,
                    output_tokens,
                    latency_ms,
                    user_rating,
                    created_at
                FROM prompt_runs
                ORDER BY id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]
