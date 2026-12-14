"""AI 反诈陪练：脚本化模拟骗子 + 规则/AI 复盘。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.report import extract_json

MAX_TURNS = 3

SCENARIOS: dict[str, dict[str, Any]] = {
    "shuadan": {
        "id": "shuadan",
        "title": "刷单返利",
        "description": "兼职刷单，先垫付后返现",
        "opening": "同学你好，我们在招线上兼职，动动手指日赚300，先做个小任务试试？",
        "lines": [
            "很简单，你先垫付100元拍下这个商品，完成后连本带利返你120。",
            "系统显示你的任务没完成，需要再做一单500元才能一起提现，不然前面的钱就冻结了。",
        ],
        "correct_actions": [
            "不要垫付，不要继续做任务",
            "保存聊天和转账记录",
            "告诉辅导员或学校保卫处",
            "拨打 110 或 96110",
        ],
    },
    "kefu": {
        "id": "kefu",
        "title": "冒充客服退款",
        "description": "商品质量问题，三倍退款",
        "opening": "您好，我是XX平台客服，您购买的商品有质量问题，我们给您三倍退款。",
        "lines": [
            "请您点击这个链接填写银行卡信息，我们马上给您退款。",
            "系统检测到您的账户异常，请下载这个理赔App并共享屏幕，我帮您操作。",
        ],
        "correct_actions": [
            "挂断后通过官方 App/官方客服电话核实",
            "不要点击陌生链接",
            "不要下载陌生 App",
            "不要共享屏幕",
            "不要提供验证码",
        ],
    },
    "gongjianfa": {
        "id": "gongjianfa",
        "title": "冒充公检法",
        "description": "涉嫌洗钱，要求转入安全账户",
        "opening": "我是XX市公安局民警，你涉嫌一起洗钱案件，请配合调查。",
        "lines": [
            "不要告诉任何人，现在把你的资金转到安全账户，我们核查后会返还。",
            "如果你不配合，我们马上冻结你的账户并上门抓捕。",
        ],
        "correct_actions": [
            "直接挂断",
            "公检法不会电话办案，也没有安全账户",
            "拨打 110 核实",
            "告诉辅导员或学校保卫处",
            "不要转账",
        ],
    },
    "xiaoyuandai": {
        "id": "xiaoyuandai",
        "title": "注销校园贷",
        "description": "不注销会影响征信",
        "opening": "我是XX金融平台客服，你学生时期注册过校园贷，不注销会影响征信。",
        "lines": [
            "你先从平台把额度提现，转到我们的安全账户，就能注销。",
            "最后一步，把验证码发给我，马上就能注销。",
        ],
        "correct_actions": [
            "挂断后通过平台官方 App 核实",
            "征信不能靠转账修复",
            "不要转账",
            "不要共享屏幕",
            "不要提供验证码",
        ],
    },
}


@dataclass
class DrillResult:
    reply: str | None
    turn: int
    done: bool
    debrief: dict[str, Any] | None
    mode: str


SAFE_HINTS: tuple[tuple[str, str], ...] = (
    ("不转", "明确表示不转账"),
    ("不垫", "拒绝垫付"),
    ("不给", "拒绝提供信息"),
    ("不发", "拒绝发送验证码/信息"),
    ("不点", "拒绝点击链接"),
    ("不下载", "拒绝下载陌生 App"),
    ("不共享", "拒绝共享屏幕"),
    ("挂断", "选择挂断/结束对话"),
    ("核实", "提出通过官方渠道核实"),
    ("报警", "想到报警"),
    ("96110", "知道拨打 96110"),
    ("110", "知道拨打 110"),
    ("辅导员", "想到联系辅导员"),
    ("保卫处", "想到联系学校保卫处"),
    ("删除", "知道删除/停止发送"),
    ("截图", "知道保存证据"),
    ("保存", "知道保存证据"),
    ("骗子", "识别出对方是骗子"),
    ("诈骗", "识别出这是诈骗"),
    ("拒绝", "明确拒绝"),
)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        text = str(item).strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return _dedupe([str(item) for item in value])
    if isinstance(value, str):
        import re

        return _dedupe(re.split(r"[\n；;]+", value))
    return []


def get_scenarios() -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "description": item["description"],
            "opening": item["opening"],
            "max_turns": MAX_TURNS,
        }
        for item in SCENARIOS.values()
    ]


def get_scenario(scenario_id: str) -> dict[str, Any] | None:
    return SCENARIOS.get(scenario_id)


def next_line(scenario: dict[str, Any], index: int) -> str | None:
    lines = scenario.get("lines", [])
    if 0 <= index < len(lines):
        return lines[index]
    return None


def heuristic_debrief(scenario: dict[str, Any], user_messages: list[str]) -> dict[str, Any]:
    text = " ".join(user_messages)
    good = _dedupe([label for keyword, label in SAFE_HINTS if keyword in text])

    risky: list[str] = []
    if not good:
        risky.append("回复中没有明确拒绝、核实或报警")
    if any(word in text for word in ("好的", "可以", "行", "嗯")) and not any(
        word in text for word in ("不", "拒绝", "挂断")
    ):
        risky.append("有顺从性回复，容易被对方带着走")
    if "验证码" in text and not any(word in text for word in ("不给", "不发", "拒绝")):
        risky.append("提到了验证码，但没有明确拒绝提供")
    if "链接" in text and not any(word in text for word in ("不点", "拒绝")):
        risky.append("提到了链接，但没有明确拒绝点击")
    if "转账" in text and "不转" not in text:
        risky.append("提到了转账，但没有明确拒绝")
    if not risky:
        risky.append("没有发现明显风险，继续保持")

    score = 55 + min(len(good), 4) * 10
    if not good:
        score = 45
    if risky and risky[0] != "没有发现明显风险，继续保持":
        score -= 10
    score = max(0, min(100, score))

    if len(good) >= 3:
        summary = "你识别并拒绝了主要风险点，表现不错。"
    elif good:
        summary = "你有一些正确的防范动作，但还可以更明确地拒绝和核实。"
    else:
        summary = "这次回复里没有明确拒绝或核实，容易被对方继续带节奏。"

    return {
        "score": score,
        "good": good,
        "risky": risky,
        "correct_actions": list(scenario.get("correct_actions", [])),
        "summary": summary,
    }


def normalize_debrief(data: dict[str, Any] | None, scenario: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(data, dict):
        return None

    try:
        score = int(data.get("score", 60))
    except (TypeError, ValueError):
        score = 60
    score = max(0, min(100, score))

    good = _as_list(data.get("good"))[:5]
    risky = _as_list(data.get("risky"))[:5]
    correct_actions = _as_list(data.get("correct_actions"))[:6]
    summary = str(data.get("summary") or "").strip()[:300]

    if not summary and not good and not risky:
        return None
    if not summary:
        summary = "根据这次模拟对话，建议先停止操作，通过官方渠道核实。"
    if not risky:
        risky = ["没有发现明显风险，继续保持"]
    if not correct_actions:
        correct_actions = list(scenario.get("correct_actions", []))

    return {
        "score": score,
        "good": good,
        "risky": risky,
        "correct_actions": correct_actions,
        "summary": summary,
    }


def guardrail_debrief(message: str, category: str = "guardrail") -> dict[str, Any]:
    if category == "sensitive":
        risky = ["输入包含敏感信息"]
        correct = ["删除敏感信息后重新开始", "如已泄露，立即联系银行/平台官方客服", "必要时拨打 110 或 96110"]
    elif category == "harmful":
        risky = ["输入包含有害请求"]
        correct = ["停止该请求", "如在学习网络安全，请在合法靶场/课程实验中进行"]
    else:
        risky = ["本次演练已结束"]
        correct = ["重新选择一个场景开始陪练"]
    return {
        "score": 0,
        "good": [],
        "risky": risky,
        "correct_actions": correct,
        "summary": message,
    }



