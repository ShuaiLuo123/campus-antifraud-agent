"""可疑信息鉴定报告：规则兜底 + LLM JSON 解析。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


@dataclass
class Report:
    risk_level: str
    scam_type: str
    summary: str
    red_flags: list[str]
    actions: list[str]
    verify_channels: list[str]
    sources: list[dict[str, Any]]
    mode: str


SCAM_RULES: list[dict[str, Any]] = [
    {
        "type": "刷单返利",
        "keywords": ("刷单", "返利", "返佣", "垫付", "佣金", "做任务", "日赚", "点赞"),
        "flags": (
            "以兼职刷单/做任务返利为名",
            "要求先垫付、充值或连续做任务",
            "以任务未完成/账户冻结为由继续要钱",
        ),
        "actions": (
            "不要垫付，不要继续做任务",
            "不要相信“再转一笔就能返现/解冻”",
            "保存聊天和转账记录，及时告知辅导员或学校保卫处",
        ),
    },
    {
        "type": "冒充客服退款",
        "keywords": ("客服", "退款", "理赔", "快递丢失", "商品质量", "误开会员", "共享屏幕"),
        "flags": (
            "自称客服/物流/平台工作人员",
            "以退款、理赔、误开会员为由联系",
            "要求共享屏幕、提供验证码或下载陌生 App",
        ),
        "actions": (
            "挂断后通过官方 App/官方客服电话核实",
            "不要共享屏幕",
            "不要提供验证码",
        ),
    },
    {
        "type": "冒充公检法",
        "keywords": ("公检法", "公安", "警察", "检察院", "法院", "涉嫌", "洗钱", "安全账户", "通缉"),
        "flags": (
            "自称公检法人员",
            "以涉嫌洗钱/犯罪为由施压",
            "要求转账到“安全账户”或提供银行卡信息",
        ),
        "actions": (
            "直接挂断",
            "公检法不会电话办案，也没有“安全账户”",
            "可拨打 110 核实",
        ),
    },
    {
        "type": "网络贷款",
        "keywords": ("贷款", "放款", "保证金", "解冻费", "验资", "无抵押", "低息"),
        "flags": (
            "宣称无抵押/低门槛/秒放款",
            "要求先交保证金、解冻费、验资费",
        ),
        "actions": (
            "不要交任何前期费用",
            "通过银行或持牌金融机构官方渠道办理",
            "不要向个人账户转账",
        ),
    },
    {
        "type": "虚假征信/注销校园贷",
        "keywords": ("注销校园贷", "校园贷", "征信", "修复征信", "学生账户"),
        "flags": (
            "自称金融平台客服",
            "以“注销校园贷/影响征信”为由施压",
            "要求转账或共享屏幕",
        ),
        "actions": (
            "挂断后通过平台官方 App 核实",
            "征信不能靠转账“修复”",
            "不要转账、不要共享屏幕",
        ),
    },
    {
        "type": "游戏交易",
        "keywords": ("游戏", "账号", "装备", "点券", "充值", "解冻"),
        "flags": (
            "低价充值/买卖游戏账号或装备",
            "要求脱离正规平台私下交易",
            "以“账号冻结/解冻费”为由继续要钱",
        ),
        "actions": (
            "使用正规交易平台",
            "不要私下转账",
            "不要向陌生人提供账号密码和验证码",
        ),
    },
    {
        "type": "助学金/奖学金诈骗",
        "keywords": ("助学金", "奖学金", "资助", "补贴", "手续费"),
        "flags": (
            "冒充老师/资助部门/教育部门",
            "以助学金、奖学金发放为由联系",
            "要求先交手续费或提供银行卡验证码",
        ),
        "actions": (
            "通过学校资助中心/辅导员核实",
            "正规资助不会先收费",
            "不要提供验证码和银行卡密码",
        ),
    },
    {
        "type": "裸聊敲诈",
        "keywords": ("裸聊", "私密视频", "视频聊天", "通讯录", "曝光"),
        "flags": (
            "陌生网友诱导私密视频/裸聊",
            "要求下载不明 App",
            "以曝光通讯录/视频相威胁",
        ),
        "actions": (
            "立即停止，不要转账",
            "保存证据并报警",
            "不要因为害怕而继续妥协",
        ),
    },
    {
        "type": "冒充熟人",
        "keywords": ("熟人", "同学", "老师", "辅导员", "借钱", "代付"),
        "flags": (
            "冒充熟人/同学/老师/辅导员",
            "以急需用钱、代付、帮忙转账为由",
            "要求私下转账",
        ),
        "actions": (
            "通过电话或当面核实",
            "不要仅凭聊天记录转账",
            "发现账号被盗及时提醒对方",
        ),
    },
    {
        "type": "虚假购物",
        "keywords": ("低价", "二手", "门票", "代购", "定金", "私下交易"),
        "flags": (
            "明显低价/内部渠道",
            "要求脱离平台私下交易",
            "要求先交定金/保证金",
        ),
        "actions": (
            "使用有担保的正规平台",
            "不要脱离平台付款",
            "保留商品页面和聊天记录",
        ),
    },
]

GENERIC_FLAGS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("链接", "http://", "https://"), "包含不明链接", "不要点击链接，通过官方渠道核实"),
    (("二维码", "扫码"), "要求扫码", "不要扫来源不明的二维码"),
    (("银行卡", "银行卡号"), "涉及银行卡信息", "不要提供银行卡号、密码和验证码"),
    (("验证码",), "索要验证码", "验证码等于临时密码，任何人都不要给"),
    (("转账", "汇款", "打款"), "要求转账/汇款", "不要向对方转账，先停下来核实"),
    (("安全账户",), "要求转入“安全账户”", "公检法没有安全账户，直接挂断并拨 110"),
    (("共享屏幕", "屏幕共享"), "要求共享屏幕", "不要共享屏幕，可能泄露验证码和账户信息"),
    (("下载", "App", "APP"), "要求下载陌生 App", "只从官方应用商店下载，不安装对方发来的安装包"),
    (("限时", "名额有限", "马上", "立即", "尽快"), "制造紧迫感", "越急越要停下来核实"),
    (("身份证",), "索要身份证信息", "不要提供身份证号、照片或手持证件照"),
    (("保证金", "解冻费", "手续费", "验资", "押金"), "要求先交费", "放款/退款前先收费的，基本是诈骗"),
)

STANDARD_ACTIONS = (
    "不要向对方转账",
    "不要提供密码、验证码、银行卡号",
    "通过官方 App/官网客服/学校保卫处核实",
    "如已转账，立即拨打 110 或 96110，并联系银行",
)

DEFAULT_VERIFY = ("110", "96110", "学校保卫处/辅导员", "官方 App/官网客服")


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
        return _dedupe(re.split(r"[\n；;]+", value))
    return []


def normalize_risk(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return "无法判断"
    lowered = text.lower()
    if "高" in text or "high" in lowered:
        return "高"
    if "中" in text or "medium" in lowered:
        return "中"
    if "低" in text or "low" in lowered:
        return "低"
    return "无法判断"


def heuristic_report(text: str, sources: list[dict[str, Any]], mode: str = "mock") -> Report:
    text = (text or "").strip()
    matched_rule = None
    best_hits = 0
    for rule in SCAM_RULES:
        hits = sum(1 for keyword in rule["keywords"] if keyword in text)
        if hits > best_hits:
            best_hits = hits
            matched_rule = rule

    red_flags: list[str] = []
    actions: list[str] = []
    scam_type = "暂未匹配到明确骗局类型"

    if matched_rule:
        scam_type = matched_rule["type"]
        red_flags.extend(matched_rule["flags"])
        actions.extend(matched_rule["actions"])

    for keywords, flag, action in GENERIC_FLAGS:
        if any(keyword in text for keyword in keywords):
            red_flags.append(flag)
            actions.append(action)

    red_flags = _dedupe(red_flags)
    actions = _dedupe(actions)

    if not red_flags:
        risk_level = "无法判断"
        summary = (
            "暂未发现明显的诈骗关键词，但仅凭文字无法完全判断。"
            "涉及转账、链接、验证码时，请先通过官方渠道核实。"
        )
        actions = ["不要向对方转账", "不要点击不明链接", "不要提供验证码/银行卡号", "通过官方渠道核实"]
    else:
        score = len(red_flags) + (2 if matched_rule else 0)
        if score >= 4:
            risk_level = "高"
        elif score >= 2:
            risk_level = "中"
        else:
            risk_level = "低"

        if matched_rule:
            summary = (
                f"这段信息包含 {len(red_flags)} 个风险信号，疑似“{scam_type}”。"
                "建议先停止操作，不要转账、不要点链接、不要提供验证码，通过官方渠道核实。"
            )
        else:
            summary = (
                f"这段信息包含 {len(red_flags)} 个风险信号，暂未匹配到明确骗局类型。"
                "建议先停止操作，通过官方渠道核实。"
            )

    actions = _dedupe(actions + list(STANDARD_ACTIONS))
    if len(actions) > 8:
        actions = actions[:7]
        if not any("110" in action or "96110" in action for action in actions):
            actions.append(STANDARD_ACTIONS[-1])

    verify_channels = list(DEFAULT_VERIFY)
    if "银行" in text or "转账" in text or "汇款" in text:
        verify_channels.append("银行/支付平台官方客服")

    return Report(
        risk_level=risk_level,
        scam_type=scam_type,
        summary=summary,
        red_flags=red_flags[:6],
        actions=actions[:8],
        verify_channels=verify_channels[:5],
        sources=sources,
        mode=mode,
    )


def guardrail_report(message: str, category: str = "guardrail") -> Report:
    if category == "sensitive":
        scam_type = "输入包含敏感信息"
        actions = [
            "删除敏感信息后重新提交",
            "如已泄露，立即联系银行/平台官方客服",
            "必要时拨打 110 或 96110",
        ]
    elif category == "harmful":
        scam_type = "输入包含有害请求"
        actions = [
            "停止该请求",
            "如在学习网络安全，请在合法靶场/课程实验中进行",
            "遇到可疑情况可以问我如何识别和防范",
        ]
    elif category == "too_long":
        scam_type = "输入过长"
        actions = ["缩短内容后重试", "只保留可疑短信/聊天文字的关键部分"]
    else:
        scam_type = "无法判断"
        actions = ["请输入需要鉴定的可疑信息"]

    return Report(
        risk_level="无法判断",
        scam_type=scam_type,
        summary=message,
        red_flags=[],
        actions=actions,
        verify_channels=["110", "96110", "学校保卫处/辅导员"],
        sources=[],
        mode="guardrail",
    )


def extract_json(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def normalize_report(data: dict[str, Any] | None, sources: list[dict[str, Any]]) -> Report | None:
    if not isinstance(data, dict):
        return None

    risk_level = normalize_risk(data.get("risk_level"))
    scam_type = str(data.get("scam_type") or "").strip()[:40] or "无法判断"
    summary = str(data.get("summary") or "").strip()[:600]
    red_flags = _as_list(data.get("red_flags"))[:6]
    actions = _as_list(data.get("actions"))[:7]
    verify_channels = _as_list(data.get("verify_channels"))[:5]

    if not summary and not red_flags and not actions:
        return None

    if not summary:
        summary = "根据现有资料无法给出明确结论，建议通过官方渠道核实。"
    if not actions:
        actions = ["不要向对方转账", "不要点击不明链接", "不要提供验证码/银行卡号", "通过官方渠道核实"]
    if not verify_channels:
        verify_channels = ["110", "96110", "学校保卫处/辅导员"]

    if not any("110" in action or "96110" in action for action in actions):
        actions.append("如已转账，立即拨打 110 或 96110，并联系银行/学校保卫处")

    return Report(
        risk_level=risk_level,
        scam_type=scam_type,
        summary=summary,
        red_flags=red_flags,
        actions=actions[:8],
        verify_channels=verify_channels,
        sources=sources,
        mode="llm",
    )
