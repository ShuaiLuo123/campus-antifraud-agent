"""OpenAI 兼容接口调用，不依赖第三方 SDK。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

import config


class LLMError(RuntimeError):
    pass


def is_available() -> bool:
    return not config.MOCK_MODE and bool(config.LLM_API_KEY)


def chat(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 900,
) -> str:
    if not is_available():
        raise LLMError("未配置大模型 API，当前为演示模式")

    payload = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        f"{config.LLM_BASE_URL}/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.LLM_API_KEY}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=config.LLM_TIMEOUT) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise LLMError(f"大模型接口返回错误（HTTP {exc.code}）：{body}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"无法连接大模型接口：{exc.reason}") from exc
    except TimeoutError as exc:
        raise LLMError("大模型接口超时") from exc

    try:
        parsed = json.loads(raw)
        content = parsed["choices"][0]["message"].get("content") or ""
        return content.strip()
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise LLMError("大模型接口返回格式异常") from exc
