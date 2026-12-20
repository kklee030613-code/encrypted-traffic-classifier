"""README의 prediction/feature CSV 형식을 공통 형식으로 변환합니다."""

import csv
from datetime import datetime


def _number(value, default=0, kind=int):
    if value is None or str(value).strip() == "":
        return default

    if kind is int:
        return int(float(value))

    return float(value)


def load_csv(path, mode="report"):
    """CSV를 읽어 공통 딕셔너리 목록을 반환합니다.

    mode:
        report: 시각이 없는 feature 행은 현재 시각 사용
        anomaly: 시각이 없으면 00:00:00 사용

    prediction CSV에 send_bytes와 recv_bytes 열이 있으면 그대로 사용합니다.
    없는 예전 로그는 send_bytes=0, recv_bytes=total_bytes로 처리합니다.
    """
    records = []

    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = set(reader.fieldnames or [])

        prediction_format = bool({"predicted", "smoothed"} & fields)
        feature_format = "app_label" in fields

        if not prediction_format and not feature_format:
            raise ValueError(
                "CSV에 predicted, smoothed 또는 app_label 열이 필요합니다."
            )

        for row_number, row in enumerate(reader, start=2):
            try:
                total_bytes = _number(row.get("total_bytes"))
                total_packet = _number(row.get("total_packet"))

                if prediction_format:
                    app = (
                        (row.get("smoothed") or "").strip()
                        or (row.get("predicted") or "").strip()
                        or "unknown"
                    )
                    stamp = (row.get("time") or "").strip()

                    if not stamp and mode == "anomaly":
                        stamp = "00:00:00"

                    confidence = _number(
                        row.get("confidence"),
                        default=0.0,
                        kind=float,
                    )
                    has_direction = {"send_bytes", "recv_bytes"} <= fields
                    send_bytes = _number(row.get("send_bytes")) if has_direction else 0
                    recv_bytes = _number(row.get("recv_bytes")) if has_direction else total_bytes

                else:
                    app = (row.get("app_label") or "").strip() or "unknown"
                    timestamp = (row.get("window_start_time") or "").strip()

                    if timestamp:
                        stamp = datetime.fromtimestamp(
                            float(timestamp)
                        ).strftime("%H:%M:%S")
                    elif mode == "report":
                        stamp = datetime.now().strftime("%H:%M:%S")
                    else:
                        stamp = "00:00:00"

                    confidence = 1.0
                    send_bytes = _number(row.get("send_bytes"))
                    recv_bytes = _number(row.get("recv_bytes"))

                server = (
                    (row.get("server") or "").strip()
                    or (row.get("dst_ip") or "").strip()
                )

                if min(total_packet, total_bytes, send_bytes, recv_bytes) < 0:
                    raise ValueError("음수 트래픽 값")

                records.append(
                    {
                        "time": stamp,
                        "app": app,
                        "confidence": confidence,
                        "packets": total_packet,
                        "bytes": total_bytes,
                        "send_bytes": send_bytes,
                        "recv_bytes": recv_bytes,
                        "server": server,
                        "row_number": row_number,
                    }
                )

            except (ValueError, OverflowError, OSError) as exc:
                raise ValueError(
                    f"CSV {row_number}번째 행의 값이 올바르지 않습니다: {exc}"
                ) from exc

    return records
