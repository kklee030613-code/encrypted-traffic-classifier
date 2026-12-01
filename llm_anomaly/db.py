"""이상 탐지 판정 결과 저장."""

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS anomaly_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    flow_id TEXT NOT NULL,
    time_text TEXT NOT NULL,
    app TEXT NOT NULL,
    total_bytes INTEGER NOT NULL,
    send_bytes INTEGER NOT NULL,
    recv_bytes INTEGER NOT NULL,
    rules TEXT NOT NULL,
    verdict TEXT NOT NULL,
    severity TEXT NOT NULL,
    reason TEXT NOT NULL,
    recommendation TEXT NOT NULL
);
"""


def _connect():
    path = Path(os.getenv("LLM_ANOMALY_DB_PATH", "llm_data/llm_anomaly.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10)
    conn.executescript(SCHEMA)
    return conn


def init_db():
    conn = _connect()
    conn.close()


def save_result(result):
    flow = result["flow"]

    conn = _connect()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO anomaly_alerts (
                    created_at, flow_id, time_text, app,
                    total_bytes, send_bytes, recv_bytes,
                    rules, verdict, severity, reason, recommendation
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                    str(flow.get("flow_id", "")),
                    str(flow.get("time", "")),
                    str(flow.get("app", "unknown")),
                    int(flow.get("bytes", 0)),
                    int(flow.get("send_bytes", 0)),
                    int(flow.get("recv_bytes", 0)),
                    json.dumps(result["rules"], ensure_ascii=False),
                    result["verdict"],
                    result["severity"],
                    result["reason"],
                    result["recommendation"],
                ),
            )
    finally:
        conn.close()