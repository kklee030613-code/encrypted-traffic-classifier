"""Mock 또는 OpenRouter LLM 클라이언트.

실제 API 키는 OPENROUTER_API_KEY 환경 변수에서만 읽습니다.
"""

import json
import os
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    """LLM 설정 또는 호출 오류."""


def is_mock():
    value = os.getenv("ENABLE_MOCK_LLM", "true").strip().lower()

    if value in ("true", "1", "yes", "on"):
        return True
    if value in ("false", "0", "no", "off"):
        return False

    raise LLMError("ENABLE_MOCK_LLM은 true 또는 false여야 합니다.")


def chat(system_prompt, user_prompt, mock_response):
    """LLM 텍스트 응답을 반환합니다.

    mock_response는 문자열 또는 인자 없는 함수입니다.
    API 오류 메시지의 본문은 출력하지 않아 민감정보 노출을 줄입니다.
    """
    if is_mock():
        return mock_response() if callable(mock_response) else mock_response

    provider = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
    if provider != "openrouter":
        raise LLMError("지원하는 LLM_PROVIDER는 openrouter입니다.")

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise LLMError(
            "OPENROUTER_API_KEY 환경 변수가 없습니다. "
            "Mock 테스트에는 ENABLE_MOCK_LLM=true를 사용하세요."
        )

    model = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini").strip()
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise LLMError(f"OpenRouter 호출 실패: HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise LLMError("OpenRouter 네트워크 호출에 실패했습니다.") from None
    except (ValueError, UnicodeDecodeError):
        raise LLMError("OpenRouter 응답을 읽을 수 없습니다.") from None

    try:
        content = body["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise TypeError
        return content.strip()
    except (KeyError, IndexError, TypeError):
        raise LLMError("OpenRouter 응답 형식이 예상과 다릅니다.") from None