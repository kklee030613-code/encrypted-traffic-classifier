"""5초 윈도우의 규칙 기반 이상 후보 추출."""

from datetime import time


def _hour(value):
    try:
        return time.fromisoformat(str(value)).hour
    except ValueError:
        return None


def detect_candidates(flows, known_servers=None):
    """규칙에 맞는 후보를 반환합니다.

    known_servers가 제공되면 목록에 없는 서버를 후보로 처리합니다.
    전달된 집합은 수정하지 않습니다.
    """
    seen = set(known_servers) if known_servers is not None else None
    candidates = []

    for flow in flows:
        total = int(flow.get("bytes", 0))
        sent = int(flow.get("send_bytes", 0))
        confidence = float(flow.get("confidence", 0))
        app = str(flow.get("app", "unknown"))
        stamp = str(flow.get("time", ""))
        server = str(flow.get("server", "")).strip()

        rules = []

        if total > 3_000_000:
            rules.append("high_volume")

        hour = _hour(stamp)
        if hour is not None and 0 <= hour < 6:
            if sent >= 500_000:
                rules.append("late_night_upload")
            elif total >= 1_000_000:
                rules.append("late_night_high_traffic")

        if sent > 1_000_000:
            rules.append("high_upload_volume")
        elif total > 500_000 and sent / total >= 0.7:
            rules.append("high_upload_ratio")

        if app.lower() == "unknown":
            rules.append("unknown_app")
        elif confidence < 0.5:
            rules.append("low_confidence")

        if server and seen is not None:
            if server not in seen:
                rules.append("unseen_server")
            seen.add(server)

        if rules:
            candidates.append({"flow": dict(flow), "rules": rules})

    return candidates