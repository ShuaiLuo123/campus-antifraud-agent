"""实际调用一次大模型，检查 .env 配置是否可用。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config
from services import llm


def main() -> int:
    if not config.LLM_API_KEY:
        print("未检测到 LLM_API_KEY。")
        print("请先运行：.\\venv\\Scripts\\python.exe scripts\\setup_llm.py")
        return 1

    if config.MOCK_MODE:
        print("当前 MOCK_MODE=1，表示强制演示模式。")
        print("如果要调用真实模型，请把 .env 里的 MOCK_MODE 改成 auto 或 0，再运行本脚本。")
        return 1

    print(f"正在调用：{config.LLM_BASE_URL} / {config.LLM_MODEL}")
    started = time.time()
    try:
        text = llm.chat(
            [{"role": "user", "content": "只回复两个字：正常"}],
            temperature=0,
            max_tokens=20,
        )
    except Exception as exc:
        print(f"调用失败：{type(exc).__name__}: {str(exc)[:300]}")
        print("请检查 Key、Base URL、模型名、余额/额度，以及本机网络。")
        return 1

    elapsed = time.time() - started
    print(f"调用成功：{elapsed:.2f}s")
    print(f"模型返回：{text[:100]}")
    print("下一步：运行 scripts\\evaluate.py 和 scripts\\evaluate_report.py 获取真实评测数据。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
