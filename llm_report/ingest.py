"""트래픽 예측 결과를 SQLite에 저장하고 집계합니다."""

import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

from llm_common.csv_loader import load_csv


SCHEMA = """
CREATE TABLE IF NOT EXISTS traffic_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    recorded_at TEXT NOT NULL,
    app_label TEXT NOT NULL,
    confidence REAL NOT NULL,
    total_packet INTEGER NOT NULL,
    total_bytes INTEGER NOT NULL,
    send_bytes INTEGER NOT NULL,
    recv_bytes INTEGER NOT NULL,
    duration_sec INTEGER NOT NULL,
    source_file TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_traffic_user_time
ON traffic_logs(user_id, recorded_at);
"""


def db_path():
    return Path(os.getenv("LLM_REPORT_DB_PATH", "llm_data/llm_report.db"))


def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _timestamp_for_date(log_date, time_text):
    # 날짜와 시각을 실제 datetime으로 검증합니다.
    day = date.fromisoformat(log_date)
    text = time_text or "00:00:00"

    if len(text) == 5:
        text += ":00"

    value = datetime.fromisoformat(f"{day.isoformat()}T{text}")
    return value.strftime("%Y-%m-%dT%H:%M:%S")


def ingest_csv(csv_path, user_id=1, log_date=None, window_sec=5):
    """CSV를 적재합니다.

    같은 사용자/파일명/날짜의 기존 CSV 적재분은 트랜잭션으로 교체합니다.
    """
    if window_sec <= 0:
        raise ValueError("window_sec는 양수여야 합니다.")

    target_date = date.fromisoformat(
        log_date or date.today().isoformat()
    ).isoformat()

    source = Path(csv_path).name
    records = load_csv(csv_path, mode="report")

    rows = [
        (
            user_id,
            _timestamp_for_date(target_date, row["time"]),
            row["app"],
            row["confidence"],
            row["packets"],
            row["bytes"],
            row["send_bytes"],
            row["recv_bytes"],
            window_sec,
            source,
        )
        for row in records
    ]

    conn = connect()
    try:
        with conn:
            conn.execute(
                """
                DELETE FROM traffic_logs
                WHERE user_id = ?
                  AND source_file = ?
                  AND substr(recorded_at, 1, 10) = ?
                """,
                (user_id, source, target_date),
            )
            conn.executemany(
                """
                INSERT INTO traffic_logs (
                    user_id, recorded_at, app_label, confidence,
                    total_packet, total_bytes, send_bytes, recv_bytes,
                    duration_sec, source_file
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
    finally:
        conn.close()

    return len(rows)


def log_window(
    ts,
    app,
    confidence,
    feats,
    source_file="live",
    window_sec=5,
    user_id=1,
):
    """기존 src.live_predict.Predictor가 호출하는 실시간 저장 함수."""
    stamp = datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%dT%H:%M:%S")

    conn = connect()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO traffic_logs (
                    user_id, recorded_at, app_label, confidence,
                    total_packet, total_bytes, send_bytes, recv_bytes,
                    duration_sec, source_file
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    stamp,
                    str(app),
                    float(confidence),
                    int(feats.get("total_packet", 0)),
                    int(feats.get("total_bytes", 0)),
                    int(feats.get("send_bytes", 0)),
                    int(feats.get("recv_bytes", 0)),
                    int(window_sec),
                    Path(source_file).name,
                ),
            )
    finally:
        conn.close()


def aggregate(user_id, start=None, end=None, daily=False):
    """사용자별 앱 집계. start/end는 ISO 시각이며 양 끝을 포함합니다."""
    conditions = ["user_id = ?"]
    params = [user_id]

    if start:
        conditions.append("recorded_at >= ?")
        params.append(start)

    if end:
        conditions.append("recorded_at <= ?")
        params.append(end)

    day_column = "substr(recorded_at, 1, 10) AS day," if daily else ""
    grouping = "day, app_label" if daily else "app_label"

    query = f"""
        SELECT
            {day_column}
            app_label,
            COUNT(*) AS windows,
            SUM(duration_sec) AS duration_sec,
            SUM(total_packet) AS packets,
            SUM(total_bytes) AS total_bytes,
            SUM(send_bytes) AS send_bytes,
            SUM(recv_bytes) AS recv_bytes,
            ROUND(AVG(confidence), 3) AS avg_confidence
        FROM traffic_logs
        WHERE {" AND ".join(conditions)}
        GROUP BY {grouping}
        ORDER BY {grouping}
    """

    conn = connect()
    try:
        return [dict(row) for row in conn.execute(query, params).fetchall()]
    finally:
        conn.close()