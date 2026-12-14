@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   校园反诈哨兵 - 本地启动
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 正在创建虚拟环境...
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 (
        echo.
        echo 创建虚拟环境失败。请确认已安装 Python 3.10+，并勾选 Add Python to PATH。
        echo 下载地址：https://www.python.org/downloads/
        pause
        exit /b 1
    )
    echo [2/3] 正在安装依赖，第一次可能需要几分钟...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo 依赖安装失败。可以尝试使用国内镜像：
        echo ".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        pause
        exit /b 1
    )
) else (
    echo [1/3] 已检测到 .venv
    echo [2/3] 跳过依赖安装；如果启动报错，请删除 .venv 后重新运行
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [3/3] 已生成 .env（默认演示模式）
) else (
    echo [3/3] 使用现有 .env
)

echo.
echo 启动后打开：http://127.0.0.1:5000
echo 停止服务：按 Ctrl+C，或直接关闭本窗口
echo 想用真实大模型：另开窗口运行 .venv\Scripts\python.exe scripts\setup_llm.py
echo.
".venv\Scripts\python.exe" app.py
pause
