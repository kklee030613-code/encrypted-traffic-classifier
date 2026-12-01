"""규칙 후보를 LLM으로 검토합니다."""

import json

from llm_anomaly.db import save_result
from llm_common.client import LLMError, chat


def _mock(candidate):
    flow = candidate["flow"]
    rules = candidate["rules"]

    # Mock은 동작 확인용 예시일 뿐 실제 보안 판정이 아닙니다.
    if (
        rules == ["high_volume"]
        and str(flow.get("app", "")).lower() == "youtube"
        and int(flow.get("send_bytes", 0)) == 0
    ):
        return json.dumps(
            {
                "verdict": "normal",
                "severity": "low",
                "reason": "[MOCK] 영상 수신에 따른 트래픽일 가능성이 있습니다.",
                "recommendation": "반복 발생 여부를 확인하세요.",
            },
            ensure_ascii=False,
        )

    return json.dumps(
        {
            "verdict": "suspicious",
            "severity": "medium",
            "reason": "[MOCK] 규칙 기반 후보가 감지되었습니다.",
            "recommendation": "실행 중인 앱과 연결을 확인하세요.",
        },
        ensure_ascii=False,
    )


def _parse(raw):
    """형식이 잘못되면 정상으로 숨기지 않고 검토 필요로 처리합니다."""
    try:
        text = raw.strip()

        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3 and lines[-1].strip() == "```":
                text = "\n".join(lines[1:-1])

        value = json.loads(text)

        if not isinstance(value, dict):
            raise ValueError

        verdict = value.get("verdict")
        severity = value.get("severity")
        reason = value.get("reason")
        recommendation = value.get("recommendation")

        if verdict not in ("suspicious", "normal", "uncertain"):
            raise ValueError
        if severity not in ("low", "medium", "high"):
            raise ValueError
        if not isinstance(reason, str) or not isinstance(recommendation, str):
            raise ValueError

        return {
            "verdict": verdict,
            "severity": severity,
            "reason": reason[:1000],
            "recommendation": recommendation[:1000],
        }

    except (ValueError, TypeError, json.JSONDecodeError):
        return {
            "verdict": "uncertain",
            "severity": "medium",
            "reason": "LLM 응답 형식을 확인할 수 없어 수동 검토가 필요합니다.",
            "recommendation": "원본 트래픽과 규칙을 직접 확인하세요.",
        }


def judge_candidates(candidates, context="CSV 트래픽"):
    results = []

    for candidate in candidates:
        flow = candidate["flow"]

        # 서버 IP/호스트명은 외부 LLM에 보내지 않습니다.
        # unseen_server 규칙이 맞았다는 사실만 전달합니다.
        payload = {
            "context": context,
            "time": flow.get("time", ""),
            "app": flow.get("app", "unknown"),
            "confidence": flow.get("confidence", 0),
            "packets": flow.get("packets", 0),
            "bytes": flow.get("bytes", 0),
            "send_bytes": flow.get("send_bytes", 0),
            "recv_bytes": flow.get("recv_bytes", 0),
            "matched_rules": candidate["rules"],
        }

        try:
            raw = chat(
                system_prompt=(
                    "당신은 트래픽 이상 후보 검토 보조자입니다. "
                    "한 윈도우만으로 정상이나 악성을 확정하지 마세요. "
                    "근거가 부족하면 uncertain을 선택하세요. "
                    "다음 JSON만 반환하세요: "
                    '{"verdict":"suspicious|normal|uncertain",'
                    '"severity":"low|medium|high",'
                    '"reason":"한국어 근거",'
                    '"recommendation":"한국어 권장 조치"}'
                ),
                user_prompt=json.dumps(payload, ensure_ascii=False),
                mock_response=lambda: _mock(candidate),
            )
            assessment = _parse(raw)

        except LLMError:
            # API 오류를 정상 판정으로 취급하지 않습니다.
            assessment = {
                "verdict": "uncertain",
                "severity": "medium",
                "reason": "LLM 호출에 실패하여 판정하지 못했습니다.",
                "recommendation": "규칙 후보를 수동으로 확인하세요.",
            }

        result = {
            "flow": flow,
            "rules": candidate["rules"],
            **assessment,
        }

        save_result(result)
        results.append(result)

    return results