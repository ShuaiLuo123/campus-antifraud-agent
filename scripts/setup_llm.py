"""交互式配置 .env 中的大模型 API Key，不会回显 Key。"""
from __future__ import annotations

import getpass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"

PROVIDERS = {
    "1": ("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat"),
    "2": ("通义千问", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "3": ("智谱", "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"),
    "4": ("OpenAI", "https://api.openai.com/v1", "gpt-4o-mini"),
    "5": ("自定义", "", ""),
}


def main() -> int:
    print("选择大模型服务商：")
    for key, (name, base_url, model) in PROVIDERS.items():
        print(f"  {key}. {name}" + (f"（{base_url} / {model}）" if base_url else "（自己填 Base URL 和模型名）"))
    choice = input("输入序号（默认 1）: ").strip() or "1"
    if choice not in PROVIDERS:
        print("序号无效，未修改 .env。")
        return 1

    name, base_url, model = PROVIDERS[choice]
    if choice == "5":
        base_url = input("Base URL（例如 https://api.example.com/v1）: ").strip()
        model = input("模型名（例如 my-model）: ").strip()
    else:
        model = input(f"模型名（默认 {model}）: ").strip() or model

    if not base_url or not model:
        print("Base URL 和模型名不能为空，未修改 .env。")
        return 1

    key = getpass.getpass("粘贴 API Key（输入不会显示）: ").strip()
    if not key:
        print("没有输入 Key，未修改 .env。")
        return 1

    content = f"""# 本文件由 scripts/setup_llm.py 生成；不要提交到 Git
MOCK_MODE=auto
LLM_API_KEY={key}
LLM_BASE_URL={base_url}
LLM_MODEL={model}
LLM_TIMEOUT=60
TOP_K=5
MAX_MESSAGE_LENGTH=2000
MAX_REPORT_LENGTH=3000
HOST=0.0.0.0
PORT=5000
"""
    ENV_PATH.write_text(content, encoding="utf-8")
    print(f"\n已写入：{ENV_PATH}")
    print(f"服务商：{name}｜模型：{model}")
    print("下一步：.\\venv\\Scripts\\python.exe scripts\\check_llm.py")
    print("如果换电脑，重新运行本脚本即可；不要把 .env 发到群里或提交到 Git。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
