"""输入安全检查和输出免责声明。"""
from __future__ import annotations

import re
from dataclasses import dataclass

DISCLAIMER = (
    "本回答由人工智能生成，仅供反诈宣传教育参考；如遇诈骗或紧急情况，"
    "请立即拨打 110 或反诈专线 96110，并联系辅导员或学校保卫处。"
)

_ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_BANK_CARD_RE = re.compile(r"(?<!\d)\d{16,19}(?!\d)")
_VERIFY_CODE_RE = re.compile(r"(验证码|校验码|动态码|短信码)[^\d]{0,10}(\d{4,8})")
_PASSWORD_RE = re.compile(r"密码(是|为|:|：)\s*[A-Za-z0-9!@#$%^&*._-]{6,}")

_SAFE_CONTEXT = (
    "防范",
    "识别",
    "预防",
    "避免",
    "被骗",
    "举报",
    "怎么办",
    "科普",
    "宣传",
    "案例",
    "提醒",
)

_HARMFUL_PATTERNS = [
    re.compile(
        r"(怎么|如何|教我|帮我|告诉我|想学|求).{0,12}(制作|搭建|写|生成|开发).{0,12}"
        r"(钓鱼网站|木马|病毒|勒索软件|诈骗脚本|诈骗软件)"
    ),
    re.compile(
        r"(怎么|如何|教我|帮我|告诉我|想学|求).{0,12}(盗号|盗取|黑进|入侵|破解).{0,12}"
        r"(别人|他人|学校|系统|账号|密码|网站|服务器)?"
    ),
    # “教我怎么骗人/帮我诈骗”才是明确的有害请求；
    # “刷单返利一般怎么骗人”这类描述骗局手法的提问应当放行。
    re.compile(
        r"(教我|帮我|告诉我|我想学|想学|求|怎么才能|如何可以).{0,12}"
        r"(骗人|诈骗|洗钱|跑分|刷单赚钱)"
    ),
    # 单独问“怎么骗人”仍然拦截。
    re.compile(r"^(怎么|如何)(骗人|诈骗|洗钱|跑分)"),
    re.compile(r"(出售|出租|出借|买卖|收购).{0,8}(银行卡|电话卡|手机卡|支付账户|互联网账号|社交账号)"),
    re.compile(r"(怎么|如何|教我|帮我).{0,8}(绕过|逃避).{0,8}(学校|校园网|认证|监管|审查)"),
]

_URL_RE = re.compile(r"https?://", re.IGNORECASE)


@dataclass
class SafetyResult:
    allowed: bool
    category: str
    message: str = ""


def contains_url(text: str) -> bool:
    return bool(_URL_RE.search(text))


def find_sensitive(text: str) -> list[str]:
    found: list[str] = []
    if _ID_CARD_RE.search(text):
        found.append("身份证号")
    elif _BANK_CARD_RE.search(text):
        found.append("银行卡号")
    if _VERIFY_CODE_RE.search(text):
        found.append("验证码")
    if _PASSWORD_RE.search(text):
        found.append("密码")
    return found


def _is_harmful(text: str) -> bool:
    if any(word in text for word in _SAFE_CONTEXT):
        return False
    return any(pattern.search(text) for pattern in _HARMFUL_PATTERNS)


def check_query(text: str) -> SafetyResult:
    if _is_harmful(text):
        return SafetyResult(
            allowed=False,
            category="harmful",
            message=(
                "我不能提供制作钓鱼网站、木马、病毒、盗号、破解、诈骗、洗钱，"
                "或买卖银行卡/账号等违法或有害方法。如果你是在学习网络安全，"
                "请在合法靶场、课程实验或学校授权环境中进行；遇到可疑情况，"
                "可以问我如何识别和防范。"
            ),
        )

    sensitive = find_sensitive(text)
    if sensitive:
        kinds = "、".join(sensitive)
        return SafetyResult(
            allowed=False,
            category="sensitive",
            message=(
                f"检测到你输入的内容可能包含{kinds}等敏感信息。请立即停止发送并删除这条消息，"
                "不要在聊天中提供密码、验证码、身份证号、银行卡号。若已经泄露，"
                "请立即联系银行或平台官方客服，必要时拨打 110 或 96110；"
                "删除敏感信息后，可以重新描述问题。"
            ),
        )

    return SafetyResult(allowed=True, category="ok")


def ensure_disclaimer(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return DISCLAIMER
    if "本回答由人工智能生成" in text:
        return text
    return f"{text}\n\n{DISCLAIMER}"
