#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "============================================"
echo "  校园反诈哨兵 - 本地启动"
echo "============================================"

if [ ! -x ".venv/bin/python" ]; then
  echo "[1/3] 正在创建虚拟环境..."
  python3 -m venv .venv
  echo "[2/3] 正在安装依赖，第一次可能需要几分钟..."
  .venv/bin/python -m pip install -r requirements.txt
else
  echo "[1/3] 已检测到 .venv"
fi

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "[3/3] 已生成 .env（默认演示模式）"
fi

echo ""
echo "启动后打开：http://127.0.0.1:5000"
echo "停止服务：按 Ctrl+C"
echo "想用真实大模型：另开终端运行 .venv/bin/python scripts/setup_llm.py"
echo ""
exec .venv/bin/python app.py
