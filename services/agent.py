"""智能体编排：安全护栏 → 检索 → 提示词 → 大模型/演示回答。"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import config
from services import drill, llm, prompts, rag, safety
from services.report import (
    Report,
    extract_json,
    guardrail_report,
    heuristic_report,
    normalize_report,
)

logger = logging.getLogger(__name__)


@dataclass
class Answer:
    answer: str
    sources: list[dict[str, Any]]
    mode: str


class Agent:
    def __init__(self, kb_dir=config.KB_DIR, top_k=config.TOP_K):
        self.chunks = rag.load_chunks(kb_dir)
        self.index = rag.BM25Index([chunk for chunk in self.chunks if chunk.retrieval])
        self.top_k = top_k

    @property
    def chunk_count(self) -> int:
        return len(self.chunks)

    def answer(self, question: str, history: list[dict[str, str]] | None = None) -> Answer:
        question = (question or "").strip()
        if not question:
            return Answer("请输入问题。", [], "guardrail")
        if len(question) > config.MAX_MESSAGE_LENGTH:
            return Answer(
                f"问题太长了，请控制在 {config.MAX_MESSAGE_LENGTH} 字以内。",
                [],
                "guardrail",
            )

        check = safety.check_query(question)
        if not check.allowed:
            return Answer(check.message, [], check.category)

        results = self.index.search(question, self.top_k)

        messages: list[dict[str, str]] = [
            {"role": "system", "content": prompts.SYSTEM_PROMPT}
        ]
        for item in (history or [])[-6:]:
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content[:1000]})

        user_prompt = prompts.build_user_prompt(question, results)
        if safety.contains_url(question):
            user_prompt += (
                "\n\n注意：用户消息中包含链接。不要访问、点击或猜测链接内容，"
                "只根据文字特征提醒风险。"
            )
        messages.append({"role": "user", "content": user_prompt})

        if config.MOCK_MODE or not config.LLM_API_KEY:
            answer_text = self._mock_answer(results)
            mode = "mock"
        else:
            try:
                answer_text = llm.chat(messages)
                if not answer_text:
                    raise llm.LLMError("大模型返回空内容")
                mode = "llm"
            except llm.LLMError as exc:
                logger.warning("LLM call failed: %s", exc)
                answer_text = self._fallback_answer(results)
                mode = "fallback"

        sources = self._sources(results)
        answer_text = safety.ensure_disclaimer(answer_text)
        return Answer(answer_text, sources, mode)

    def report(self, text: str) -> Report:
        """生成可疑信息鉴定报告。演示模式使用规则兜底，配置 API 后使用 LLM JSON。"""
        text = (text or "").strip()
        if not text:
            return guardrail_report("请粘贴需要鉴定的可疑信息。", "empty")
        if len(text) > config.MAX_REPORT_LENGTH:
            return guardrail_report(
                f"内容太长了，请控制在 {config.MAX_REPORT_LENGTH} 字以内。",
                "too_long",
            )

        check = safety.check_query(text)
        if not check.allowed:
            return guardrail_report(check.message, check.category)

        results = self.index.search(text, self.top_k)
        sources = self._sources(results)

        if config.MOCK_MODE or not config.LLM_API_KEY:
            return heuristic_report(text, sources, mode="mock")

        try:
            raw = llm.chat(
                [
                    {"role": "system", "content": prompts.REPORT_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": prompts.build_report_prompt(text, results),
                    },
                ],
                temperature=0.1,
                max_tokens=900,
            )
            report = normalize_report(extract_json(raw), sources)
            if report is None:
                return heuristic_report(text, sources, mode="fallback")
            return report
        except llm.LLMError as exc:
            logger.warning("Report LLM call failed: %s", exc)
            return heuristic_report(text, sources, mode="fallback")

    def drill(
        self,
        scenario_id: str,
        history: list[dict[str, str]] | None = None,
        message: str = "",
        end: bool = False,
    ) -> drill.DrillResult:
        """反诈陪练：脚本化骗子话术 + 规则/AI 复盘。"""
        scenario = drill.get_scenario(scenario_id)
        if not scenario:
            return drill.DrillResult(
                None,
                0,
                True,
                drill.guardrail_debrief("场景不存在，请重新选择。", "empty"),
                "guardrail",
            )

        user_messages = [
            str(item.get("content", ""))
            for item in (history or [])
            if item.get("role") == "user" and item.get("content")
        ]
        message = (message or "").strip()
        if message:
            user_messages.append(message)

        if message:
            check = safety.check_query(message)
            if not check.allowed:
                return drill.DrillResult(
                    None,
                    len(user_messages),
                    True,
                    drill.guardrail_debrief(check.message, check.category),
                    "guardrail",
                )

        if end or len(user_messages) >= drill.MAX_TURNS:
            debrief, mode = self._make_drill_debrief(scenario, user_messages)
            return drill.DrillResult(None, len(user_messages), True, debrief, mode)

        index = len(user_messages) - 1
        line = drill.next_line(scenario, index)
        if line is None:
            debrief, mode = self._make_drill_debrief(scenario, user_messages)
            return drill.DrillResult(None, len(user_messages), True, debrief, mode)
        return drill.DrillResult(line, len(user_messages), False, None, "script")

    def _make_drill_debrief(
        self, scenario: dict[str, Any], user_messages: list[str]
    ) -> tuple[dict[str, Any], str]:
        if config.MOCK_MODE or not config.LLM_API_KEY:
            return drill.heuristic_debrief(scenario, user_messages), "mock"
        try:
            raw = llm.chat(
                [
                    {"role": "system", "content": prompts.DRILL_DEBRIEF_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": prompts.build_drill_debrief_prompt(
                            scenario, user_messages
                        ),
                    },
                ],
                temperature=0.2,
                max_tokens=700,
            )
            debrief = drill.normalize_debrief(extract_json(raw), scenario)
            if debrief:
                return debrief, "llm"
            return drill.heuristic_debrief(scenario, user_messages), "fallback"
        except llm.LLMError as exc:
            logger.warning("Drill LLM call failed: %s", exc)
            return drill.heuristic_debrief(scenario, user_messages), "fallback"

    def _sources(self, results) -> list[dict[str, Any]]:
        sources: list[dict[str, Any]] = []
        for result in results:
            chunk = result.chunk
            snippet = " ".join(chunk.text.split())
            snippet = re.sub(r"#{1,6}\s*", "", snippet)
            if len(snippet) > 180:
                snippet = snippet[:180] + "…"
            note = chunk.source_note
            if "来源：" in note:
                note = note.split("来源：", 1)[1].strip()
            if len(note) > 180:
                note = note[:180] + "…"
            sources.append(
                {
                    "title": chunk.title,
                    "file": chunk.source_file,
                    "source_note": note,
                    "url": chunk.url,
                    "snippet": snippet,
                    "score": round(result.score, 3),
                }
            )
        return sources

    def _mock_answer(self, results) -> str:
        if not results:
            return (
                "【演示模式】我在知识库里没有找到足够相关的资料。"
                "你可以换一种说法，或补充更多背景；涉及转账、验证码、银行卡等情况，"
                "请先停下来，拨打 110 或 96110 咨询。"
            )
        parts = ["【演示模式】我根据知识库找到了以下相关资料："]
        for index, result in enumerate(results, 1):
            snippet = " ".join(result.chunk.text.split())
            if len(snippet) > 200:
                snippet = snippet[:200] + "…"
            parts.append(f"[{index}] {snippet}（来源：{result.chunk.title}）")
        parts.append("接入大模型 API 后，我会把资料整理成更完整的回答。")
        return "\n\n".join(parts)

    def _fallback_answer(self, results) -> str:
        if not results:
            return (
                "大模型接口暂时不可用，知识库中也没有找到相关资料。"
                "请稍后再试，或直接拨打 110/96110 咨询。"
            )
        parts = ["大模型接口暂时不可用，以下是我从知识库中找到的相关资料："]
        for index, result in enumerate(results, 1):
            snippet = " ".join(result.chunk.text.split())
            if len(snippet) > 200:
                snippet = snippet[:200] + "…"
            parts.append(f"[{index}] {snippet}（来源：{result.chunk.title}）")
        parts.append("请以学校保卫处、公安机关的官方信息为准。")
        return "\n\n".join(parts)
