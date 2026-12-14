# 校园反诈哨兵

面向高校学生的反诈与网络安全智能体，参加第九届全国大学生网络文化节 **数智新技艺赛道 / 智能体应用**。

> 本仓库只包含源代码。作品说明 PPT、参赛文档、页面截图等不在此仓库，保存在比赛目录；本仓库不含演示视频。

## 功能

1. **反诈问答**：刷单返利、冒充客服、冒充公检法、虚假投资、网络贷款、游戏交易、助学金诈骗、注销校园贷等。
2. **可疑信息鉴定报告**：给出风险等级、疑似骗局类型、可疑点、建议动作、官方核实渠道和引用来源，支持一键复制和打印/保存 PDF。
3. **AI 反诈陪练**：选择场景和模拟骗子过招，3 轮后复盘“做得好的、需改进的、正确做法”。
4. **安全护栏**：敏感信息检测、有害请求拦截、链接提示、AI 生成标识和免责声明。
5. **演示模式**：没有 API Key 时自动使用知识库检索和规则兜底，页面仍可用。

## 技术栈

- Python 3.10+（推荐 3.12）
- Flask、waitress
- jieba、BM25、本地 Markdown 知识库
- OpenAI 兼容的大模型接口
- 原生 JavaScript / CSS，无前端构建步骤

## 快速开始

Windows 双击 `start.bat`；macOS / Linux 运行 `bash start.sh`。首次启动会自动创建 `.venv`、安装依赖，并从 `.env.example` 生成 `.env`（默认演示模式）。

也可以手动执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

macOS / Linux：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

然后打开：

```text
http://127.0.0.1:5000
```

详细步骤和常见问题见 [本地运行说明.txt](本地运行说明.txt)。

> `127.0.0.1:5000` 只对运行程序的这台电脑有效；要让其他人访问，需要部署到公网，见 [DEPLOY-DOCKER.md](DEPLOY-DOCKER.md)。

## 接入大模型

```powershell
.\.venv\Scripts\python.exe scripts\setup_llm.py
.\.venv\Scripts\python.exe scripts\check_llm.py
```

也可以直接编辑 `.env`：

```dotenv
MOCK_MODE=auto
LLM_API_KEY=你的Key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

`MOCK_MODE=auto` 表示有 Key 用大模型、没有 Key 用演示模式；`MOCK_MODE=1` 强制演示模式；`MOCK_MODE=0` 强制调用大模型。

## 配置项

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MOCK_MODE` | `auto` | `auto` / `1` / `0` |
| `LLM_API_KEY` | 空 | 大模型 API Key |
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI 兼容接口地址 |
| `LLM_MODEL` | `deepseek-chat` | 模型名 |
| `LLM_TIMEOUT` | `60` | 请求超时秒数 |
| `TOP_K` | `5` | 检索返回的知识片段数 |
| `MAX_MESSAGE_LENGTH` | `2000` | 对话输入最大长度 |
| `MAX_REPORT_LENGTH` | `3000` | 鉴定报告输入最大长度 |
| `HOST` | `0.0.0.0` | 监听地址 |
| `PORT` | `5000` | 端口 |

## API

- `GET /`：首页
- `GET /knowledge`：知识库页面
- `GET /api/health`：健康检查
- `GET /api/knowledge`：知识库文档列表
- `POST /api/chat`：反诈问答
- `POST /api/report`：可疑信息鉴定报告
- `GET /api/drill/scenarios`：反诈陪练场景
- `POST /api/drill`：反诈陪练对话/复盘

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

当前 22 个单元测试。

## 评测脚本

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py
.\.venv\Scripts\python.exe scripts\evaluate_report.py
```

- 对话评测使用 `data/test_questions.json`
- 报告评测使用 `data/report_test_cases.json`
- 运行后会生成 `data/evaluation_results.*` 和 `data/report_evaluation.*`

这些结果文件是运行后生成的，不随仓库提交。演示模式下的评测数字只代表兜底逻辑，接入真实模型后需要重新跑。

## 目录结构

```text
.
├─ app.py                     Flask 入口
├─ config.py                  环境变量配置
├─ services/
│  ├─ agent.py                智能体编排
│  ├─ rag.py                  Markdown 切块 + BM25
│  ├─ report.py               鉴定报告规则/JSON 解析
│  ├─ drill.py                反诈陪练场景/规则复盘
│  ├─ safety.py               敏感信息/有害请求护栏
│  ├─ prompts.py              对话/报告/陪练提示词
│  └─ llm.py                  OpenAI 兼容接口
├─ data/
│  ├─ knowledge/              反诈知识库示例
│  ├─ test_questions.json     24 道对话评测题
│  └─ report_test_cases.json  7 个报告测试案例
├─ templates/                 页面模板
├─ static/                    前端 CSS/JS
├─ scripts/
│  ├─ setup_llm.py            交互式配置 API Key
│  ├─ check_llm.py            调用一次大模型验证
│  ├─ evaluate.py             对话评测
│  └─ evaluate_report.py      报告评测
├─ tests/test_core.py         单元测试
├─ requirements.txt
├─ .env.example
├─ start.bat                  Windows 一键启动
├─ start.sh                   macOS / Linux 一键启动
├─ 本地运行说明.txt
├─ Dockerfile
├─ docker-compose.yml
├─ Procfile
└─ DEPLOY-DOCKER.md           公网部署步骤
```

## 部署

见 [DEPLOY-DOCKER.md](DEPLOY-DOCKER.md)。如果只是本地运行，不需要 Docker；如果要让评委直接打开智能体，需要部署到有公网 IP 的服务器。

## 安全与隐私

- 只做反诈宣传和网络安全教育，不提供攻击、破解、诈骗方法。
- 不实际访问用户发来的链接，不索要密码、验证码、身份证号、银行卡号。
- 聊天记录、报告输入和陪练记录只在浏览器当前会话中，后端不写入数据库，刷新即清空。
- 代码不记录用户问题正文；API Key 只放在 `.env` 或环境变量，不提交到 Git。
- 大模型回答可能出错，页面和回答末尾有 AI 生成标识和免责声明；紧急情况以 110/96110 和学校官方渠道为准。

## 说明

- 本仓库只公开源代码；作品说明 PPT、参赛文档、页面截图和演示视频不在本仓库。
- 示例知识库仅用于教学和演示，不构成法律意见或官方反诈宣传材料。正式使用请替换为学校保卫处、公安机关等权威来源，并保留来源和更新时间。
- 本仓库原型由 AI 编程助手辅助编写；如用于参赛，请按赛事要求如实填写 AI 使用说明并标注 AI 生成内容。
