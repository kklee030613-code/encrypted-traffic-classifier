"""콘솔 이상 알림."""


def send_alerts(results, channels=None, show_all=False):
    channels = channels or ["console"]

    if "console" not in channels:
        return

    for result in results:
        verdict = result["verdict"]

        if verdict == "normal" and not show_all:
            continue

        flow = result["flow"]

        if verdict == "suspicious":
            title = "평소와 다른 트래픽"
        elif verdict == "uncertain":
            title = "수동 확인 필요"
        else:
            title = "정상 가능성"

        print(
            f"\n[{title}] "
            f"time={flow.get('time', '')} "
            f"app={flow.get('app', 'unknown')} "
            f"severity={result['severity']}"
        )
        print(f"  rules: {', '.join(result['rules'])}")
        print(f"  reason: {result['reason']}")
        print(f"  action: {result['recommendation']}")
        print("  ※ LLM 판단은 참고용이며 확정적인 보안 판정이 아닙니다.")