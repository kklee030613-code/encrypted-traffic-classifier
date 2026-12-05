"""CSV 이상 후보 분석 CLI."""

import argparse
import sys

from llm_anomaly.alerts import send_alerts
from llm_anomaly.judge import judge_candidates
from llm_anomaly.rules import detect_candidates
from llm_common.csv_loader import load_csv


def main():
    parser = argparse.ArgumentParser(description="LLM 이상 트래픽 탐지")
    parser.add_argument("--csv", required=True)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--show-all", action="store_true")

    args = parser.parse_args()

    if args.limit < 0:
        parser.error("--limit은 0 이상이어야 합니다.")

    try:
        rows = load_csv(args.csv, mode="anomaly")

        flows = []
        for row in rows:
            flows.append(
                {
                    "flow_id": f"csv_row_{row['row_number']}",
                    "time": row["time"],
                    "app": row["app"],
                    "confidence": row["confidence"],
                    "packets": row["packets"],
                    "bytes": row["bytes"],
                    "send_bytes": row["send_bytes"],
                    "recv_bytes": row["recv_bytes"],
                    "server": row["server"],
                }
            )

        # 이 CSV 내에서 앞서 관찰한 서버를 기준으로 새 서버를 감지합니다.
        # 첫 서버도 처음 보는 서버로 표시되며, 장기 기준선은 아닙니다.
        candidates = detect_candidates(flows, known_servers=set())
        selected = candidates[:args.limit]
        results = judge_candidates(selected)

        print(
            f"Analyzed {len(rows)} rows from {args.csv}: "
            f"{len(candidates)} candidates, {len(results)} assessed."
        )
        send_alerts(results, channels=["console"], show_all=args.show_all)

        if not results:
            print("검토한 이상 후보가 없습니다.")

    except (OSError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())