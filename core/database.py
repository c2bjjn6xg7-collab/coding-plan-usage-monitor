"""
coding-plan-usage-monitor/core/database.py
SQLite data layer for local usage tracking.
"""

import sqlite3
import json
import os
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Any
from dataclasses import dataclass


@dataclass
class PlatformRecord:
    id: str
    name: str
    platform_type: str
    base_url: str
    encrypted_api_key: Optional[str]
    is_enabled: bool
    total_token_limit: Optional[int]
    total_request_limit: Optional[int]
    reset_cycle: str
    created_at: str
    updated_at: str


@dataclass
class UsageRecord:
    id: int
    platform_id: str
    model_name: Optional[str]
    endpoint: Optional[str]
    input_tokens: int
    output_tokens: int
    total_tokens: int
    request_count: int
    timestamp: str
    ttfb_ms: Optional[int] = None       # Time to First Byte (ms)
    duration_ms: Optional[int] = None   # Total request duration (ms)
    throughput: Optional[float] = None  # tokens per second


@dataclass
class DailyStat:
    platform_id: str
    model_name: Optional[str]
    date: str
    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int


@dataclass
class CalibrationRecord:
    id: int
    platform_id: str
    model_name: Optional[str]
    token_adjustment: int
    request_adjustment: int
    note: Optional[str]
    timestamp: str


class Database:
    _instance: Optional["Database"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, db_path: Optional[str] = None):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True

        if db_path is None:
            app_dir = os.path.join(os.path.expanduser("~"), ".coding-plan-usage-monitor")
            os.makedirs(app_dir, exist_ok=True)
            db_path = os.path.join(app_dir, "usage.db")

        self.db_path = db_path
        self._init_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS platforms (
                    id              TEXT PRIMARY KEY,
                    name            TEXT NOT NULL,
                    platform_type   TEXT NOT NULL,
                    base_url        TEXT NOT NULL,
                    encrypted_api_key TEXT,
                    is_enabled      INTEGER DEFAULT 1,
                    total_token_limit       INTEGER,
                    total_request_limit     INTEGER,
                    reset_cycle             TEXT NOT NULL DEFAULT 'monthly',
                    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS usage_records (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform_id     TEXT NOT NULL,
                    model_name      TEXT,
                    endpoint        TEXT,
                    input_tokens    INTEGER DEFAULT 0,
                    output_tokens   INTEGER DEFAULT 0,
                    total_tokens    INTEGER DEFAULT 0,
                    request_count   INTEGER DEFAULT 1,
                    timestamp       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    ttfb_ms         INTEGER,
                    duration_ms     INTEGER,
                    throughput      REAL,
                    FOREIGN KEY (platform_id) REFERENCES platforms(id)
                );

                CREATE INDEX IF NOT EXISTS idx_usage_platform_time
                    ON usage_records(platform_id, timestamp);
                CREATE INDEX IF NOT EXISTS idx_usage_model
                    ON usage_records(platform_id, model_name, timestamp);

                CREATE TABLE IF NOT EXISTS daily_stats (
                    platform_id     TEXT NOT NULL,
                    model_name      TEXT,
                    date            TEXT NOT NULL,
                    total_requests  INTEGER DEFAULT 0,
                    total_input_tokens   INTEGER DEFAULT 0,
                    total_output_tokens  INTEGER DEFAULT 0,
                    total_tokens    INTEGER DEFAULT 0,
                    PRIMARY KEY (platform_id, model_name, date)
                );

                CREATE TABLE IF NOT EXISTS calibration_records (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform_id     TEXT NOT NULL,
                    model_name      TEXT,
                    token_adjustment    INTEGER DEFAULT 0,
                    request_adjustment  INTEGER DEFAULT 0,
                    note            TEXT,
                    timestamp       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (platform_id) REFERENCES platforms(id)
                );
                """
            )
            # Migration: add latency columns if they don't exist (pre-v2 DB)
            cols = [r[1] for r in conn.execute("PRAGMA table_info(usage_records)").fetchall()]
            if "ttfb_ms" not in cols:
                conn.execute("ALTER TABLE usage_records ADD COLUMN ttfb_ms INTEGER")
            if "duration_ms" not in cols:
                conn.execute("ALTER TABLE usage_records ADD COLUMN duration_ms INTEGER")
            if "throughput" not in cols:
                conn.execute("ALTER TABLE usage_records ADD COLUMN throughput REAL")
            conn.commit()

    # ── Platforms ──────────────────────────────────────────────

    def add_platform(self, record: PlatformRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO platforms
                (id, name, platform_type, base_url, encrypted_api_key,
                 is_enabled, total_token_limit, total_request_limit, reset_cycle)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id, record.name, record.platform_type, record.base_url,
                    record.encrypted_api_key, int(record.is_enabled),
                    record.total_token_limit, record.total_request_limit,
                    record.reset_cycle,
                ),
            )
            conn.commit()

    def update_platform(self, record: PlatformRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE platforms SET
                    name = ?, platform_type = ?, base_url = ?, encrypted_api_key = ?,
                    is_enabled = ?, total_token_limit = ?, total_request_limit = ?,
                    reset_cycle = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    record.name, record.platform_type, record.base_url,
                    record.encrypted_api_key, int(record.is_enabled),
                    record.total_token_limit, record.total_request_limit,
                    record.reset_cycle, record.id,
                ),
            )
            conn.commit()

    def delete_platform(self, platform_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM usage_records WHERE platform_id = ?", (platform_id,))
            conn.execute("DELETE FROM daily_stats WHERE platform_id = ?", (platform_id,))
            conn.execute("DELETE FROM calibration_records WHERE platform_id = ?", (platform_id,))
            conn.execute("DELETE FROM platforms WHERE id = ?", (platform_id,))
            conn.commit()

    def get_platform(self, platform_id: str) -> Optional[PlatformRecord]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM platforms WHERE id = ?", (platform_id,)
            ).fetchone()
        return self._row_to_platform(row) if row else None

    def get_all_platforms(self) -> List[PlatformRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM platforms ORDER BY created_at").fetchall()
        return [self._row_to_platform(r) for r in rows]

    @staticmethod
    def _row_to_platform(row: sqlite3.Row) -> PlatformRecord:
        return PlatformRecord(
            id=row["id"],
            name=row["name"],
            platform_type=row["platform_type"],
            base_url=row["base_url"],
            encrypted_api_key=row["encrypted_api_key"],
            is_enabled=bool(row["is_enabled"]),
            total_token_limit=row["total_token_limit"],
            total_request_limit=row["total_request_limit"],
            reset_cycle=row["reset_cycle"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # ── Usage records ──────────────────────────────────────────

    def add_usage_record(self, record: UsageRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO usage_records
                (platform_id, model_name, endpoint, input_tokens, output_tokens,
                 total_tokens, request_count, timestamp, ttfb_ms, duration_ms, throughput)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.platform_id, record.model_name, record.endpoint,
                    record.input_tokens, record.output_tokens, record.total_tokens,
                    record.request_count, record.timestamp,
                    record.ttfb_ms, record.duration_ms, record.throughput,
                ),
            )
            conn.commit()
            self._update_daily_stat(conn, record)
            conn.commit()

    def _update_daily_stat(self, conn: sqlite3.Connection, record: UsageRecord) -> None:
        date = record.timestamp[:10] if isinstance(record.timestamp, str) else record.timestamp.strftime("%Y-%m-%d")
        conn.execute(
            """
            INSERT INTO daily_stats
            (platform_id, model_name, date, total_requests, total_input_tokens,
             total_output_tokens, total_tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(platform_id, model_name, date) DO UPDATE SET
                total_requests = total_requests + excluded.total_requests,
                total_input_tokens = total_input_tokens + excluded.total_input_tokens,
                total_output_tokens = total_output_tokens + excluded.total_output_tokens,
                total_tokens = total_tokens + excluded.total_tokens
            """,
            (
                record.platform_id, record.model_name or "__unknown__", date,
                record.request_count, record.input_tokens,
                record.output_tokens, record.total_tokens,
            ),
        )

    def get_usage_in_range(
        self, platform_id: str, start: datetime, end: datetime, model_name: Optional[str] = None
    ) -> List[UsageRecord]:
        sql = """
            SELECT * FROM usage_records
            WHERE platform_id = ? AND timestamp >= ? AND timestamp < ?
        """
        params: List[Any] = [platform_id, start.isoformat(), end.isoformat()]
        if model_name:
            sql += " AND model_name = ?"
            params.append(model_name)
        sql += " ORDER BY timestamp"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_usage(r) for r in rows]

    def get_model_usage_in_range(
        self, platform_id: str, start: datetime, end: datetime
    ) -> Dict[str, Dict[str, Any]]:
        """Returns {model_name: {requests, input_tokens, output_tokens, total_tokens, avg_ttfb_ms, avg_throughput}}"""
        sql = """
            SELECT
                COALESCE(model_name, '__unknown__') AS model,
                SUM(request_count) AS requests,
                SUM(input_tokens) AS input_tokens,
                SUM(output_tokens) AS output_tokens,
                SUM(total_tokens) AS total_tokens,
                AVG(ttfb_ms) AS avg_ttfb_ms,
                AVG(throughput) AS avg_throughput
            FROM usage_records
            WHERE platform_id = ? AND timestamp >= ? AND timestamp < ?
            GROUP BY model_name
        """
        with self._connect() as conn:
            rows = conn.execute(sql, (platform_id, start.isoformat(), end.isoformat())).fetchall()

        result: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            result[r["model"]] = {
                "requests": r["requests"] or 0,
                "input_tokens": r["input_tokens"] or 0,
                "output_tokens": r["output_tokens"] or 0,
                "total_tokens": r["total_tokens"] or 0,
                "avg_ttfb_ms": int(r["avg_ttfb_ms"]) if r["avg_ttfb_ms"] else None,
                "avg_throughput": round(r["avg_throughput"], 1) if r["avg_throughput"] else None,
            }
        return result

    @staticmethod
    def _row_to_usage(row: sqlite3.Row) -> UsageRecord:
        return UsageRecord(
            id=row["id"],
            platform_id=row["platform_id"],
            model_name=row["model_name"],
            endpoint=row["endpoint"],
            input_tokens=row["input_tokens"] or 0,
            output_tokens=row["output_tokens"] or 0,
            total_tokens=row["total_tokens"] or 0,
            request_count=row["request_count"] or 0,
            timestamp=row["timestamp"],
            ttfb_ms=row["ttfb_ms"],
            duration_ms=row["duration_ms"],
            throughput=row["throughput"],
        )

    # ── Calibration ────────────────────────────────────────────

    def add_calibration(self, record: CalibrationRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO calibration_records
                (platform_id, model_name, token_adjustment, request_adjustment, note, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record.platform_id, record.model_name,
                    record.token_adjustment, record.request_adjustment,
                    record.note, record.timestamp,
                ),
            )
            conn.commit()

    def get_calibration_sum(self, platform_id: str, since: datetime) -> Dict[str, int]:
        sql = """
            SELECT
                SUM(token_adjustment) AS tokens,
                SUM(request_adjustment) AS requests
            FROM calibration_records
            WHERE platform_id = ? AND timestamp >= ?
        """
        with self._connect() as conn:
            row = conn.execute(sql, (platform_id, since.isoformat())).fetchone()
        return {
            "tokens": row["tokens"] or 0,
            "requests": row["requests"] or 0,
        }

    # ── Export / clear ─────────────────────────────────────────

    def export_usage_to_csv(self, csv_path: str) -> None:
        import csv

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM usage_records ORDER BY timestamp"
            ).fetchall()

        headers = ["id", "platform_id", "model_name", "endpoint", "input_tokens",
                   "output_tokens", "total_tokens", "request_count", "timestamp"]
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for r in rows:
                writer.writerow([r[h] for h in headers])

    def clear_usage_data(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM usage_records")
            conn.execute("DELETE FROM daily_stats")
            conn.execute("DELETE FROM calibration_records")
            conn.commit()
