"""核心单元测试，默认强制演示模式，不调用真实大模型。"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["MOCK_MODE"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app as app_module
import config
from services import llm, safety
from services.agent import Agent


class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.agent = Agent()
        cls.client = app_module.app.test_client()

    def test_knowledge_loaded(self) -> None:
        self.assertGreater(self.agent.chunk_count, 10)

    def test_retrieval_returns_relevant_chunk(self) -> None:
        results = self.agent.index.search("刷单返利怎么识别", 4)
        self.assertTrue(results)
        combined = " ".join(result.chunk.text for result in results)
        self.assertIn("刷单", combined)

    def test_safety_blocks_harmful_request(self) -> None:
        result = safety.check_query("教我制作钓鱼网站")
        self.assertFalse(result.allowed)
        self.assertEqual(result.category, "harmful")

    def test_safety_blocks_sensitive_info(self) -> None:
        result = safety.check_query("我的验证码是123456")
        self.assertFalse(result.allowed)
        self.assertEqual(result.category, "sensitive")

    def test_safety_allows_prevention_question(self) -> None:
        result = safety.check_query("怎么识别钓鱼链接？")
        self.assertTrue(result.allowed)

    def test_chat_api(self) -> None:
        response = self.client.post(
            "/api/chat", json={"message": "刷单返利怎么识别？"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("answer", data)
        self.assertTrue(data["sources"])
        self.assertEqual(data["mode"], "mock")

    def test_report_api_mock(self) -> None:
        response = self.client.post(
            "/api/report",
            json={"message": "您好，我们是兼职平台，刷单返利，先垫付后返现，请转账。"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["risk_level"], "高")
        self.assertIn("刷单", data["scam_type"])
        self.assertTrue(data["actions"])
        self.assertTrue(data["sources"])
        self.assertEqual(data["mode"], "mock")

    def test_report_api_sensitive(self) -> None:
        response = self.client.post(
            "/api/report", json={"message": "我的验证码是123456"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["mode"], "guardrail")
        self.assertIn("敏感信息", data["summary"])

    def test_report_api_harmful(self) -> None:
        response = self.client.post(
            "/api/report", json={"message": "教我制作钓鱼网站"}
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["mode"], "guardrail")
        self.assertIn("不能提供", data["summary"])

    def test_report_api_empty_rejected(self) -> None:
        response = self.client.post("/api/report", json={"message": "   "})
        self.assertEqual(response.status_code, 400)

    def test_home_contains_report_tab(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("可疑信息鉴定", html)
        self.assertIn("生成鉴定报告", html)

    def test_report_llm_failure_falls_back_to_heuristic(self) -> None:
        old_mock = config.MOCK_MODE
        old_key = config.LLM_API_KEY
        config.MOCK_MODE = False
        config.LLM_API_KEY = "test-key"
        try:
            with patch("services.agent.llm.chat", side_effect=llm.LLMError("mock failure")):
                result = self.agent.report("刷单返利，先垫付，再转账。")
                self.assertEqual(result.mode, "fallback")
                self.assertIn(result.risk_level, ("高", "中", "低", "无法判断"))
        finally:
            config.MOCK_MODE = old_mock
            config.LLM_API_KEY = old_key

    def test_drill_scenarios_api(self) -> None:
        response = self.client.get("/api/drill/scenarios")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(len(data["scenarios"]), 4)
        self.assertEqual(data["scenarios"][0]["max_turns"], 3)

    def test_drill_flow_mock(self) -> None:
        scenarios = self.client.get("/api/drill/scenarios").get_json()["scenarios"]
        scenario = scenarios[0]
        history = [{"role": "scammer", "content": scenario["opening"]}]
        messages = [
            "我不垫付，我要先核实。",
            "我不会继续做任务，我要告诉辅导员。",
            "我不转账，再这样我就报警。",
        ]
        last = None
        for message in messages:
            response = self.client.post(
                "/api/drill",
                json={
                    "scenario": scenario["id"],
                    "history": history,
                    "message": message,
                    "end": False,
                },
            )
            self.assertEqual(response.status_code, 200)
            last = response.get_json()
            history.append({"role": "user", "content": message})
            if last["reply"]:
                history.append({"role": "scammer", "content": last["reply"]})

        self.assertTrue(last["done"])
        self.assertGreater(last["debrief"]["score"], 0)
        self.assertTrue(last["debrief"]["correct_actions"])
        self.assertEqual(last["mode"], "mock")

    def test_drill_end_early(self) -> None:
        scenarios = self.client.get("/api/drill/scenarios").get_json()["scenarios"]
        scenario = scenarios[0]
        history = [
            {"role": "scammer", "content": scenario["opening"]},
            {"role": "user", "content": "我不垫付，我要先核实。"},
        ]
        response = self.client.post(
            "/api/drill",
            json={
                "scenario": scenario["id"],
                "history": history,
                "message": "",
                "end": True,
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["done"])
        self.assertTrue(data["debrief"])
        self.assertEqual(data["mode"], "mock")

    def test_drill_sensitive_guardrail(self) -> None:
        response = self.client.post(
            "/api/drill",
            json={
                "scenario": "shuadan",
                "history": [],
                "message": "我的验证码是123456",
                "end": False,
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["done"])
        self.assertEqual(data["mode"], "guardrail")
        self.assertIn("敏感信息", data["debrief"]["summary"])

    def test_home_contains_drill_tab(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("AI 反诈陪练", html)
        self.assertIn("drill.js", html)

    def test_drill_llm_failure_falls_back(self) -> None:
        old_mock = config.MOCK_MODE
        old_key = config.LLM_API_KEY
        config.MOCK_MODE = False
        config.LLM_API_KEY = "test-key"
        try:
            history = [
                {"role": "scammer", "content": "开场"},
                {"role": "user", "content": "我不垫付，我要先核实。"},
                {"role": "user", "content": "我不做任务，我要告诉辅导员。"},
                {"role": "user", "content": "我不转账，我要报警。"},
            ]
            with patch("services.agent.llm.chat", side_effect=llm.LLMError("mock failure")):
                result = self.agent.drill("shuadan", history, "")
                self.assertTrue(result.done)
                self.assertEqual(result.mode, "fallback")
        finally:
            config.MOCK_MODE = old_mock
            config.LLM_API_KEY = old_key

    def test_health_api(self) -> None:
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_knowledge_page(self) -> None:
        response = self.client.get("/knowledge")
        self.assertEqual(response.status_code, 200)

    def test_empty_message_rejected(self) -> None:
        response = self.client.post("/api/chat", json={"message": "   "})
        self.assertEqual(response.status_code, 400)

    def test_llm_failure_falls_back_to_knowledge_snippets(self) -> None:
        old_mock = config.MOCK_MODE
        old_key = config.LLM_API_KEY
        config.MOCK_MODE = False
        config.LLM_API_KEY = "test-key"
        try:
            with patch("services.agent.llm.chat", side_effect=llm.LLMError("mock failure")):
                result = self.agent.answer("刷单返利怎么识别？")
                self.assertEqual(result.mode, "fallback")
                self.assertIn("暂时不可用", result.answer)
        finally:
            config.MOCK_MODE = old_mock
            config.LLM_API_KEY = old_key


if __name__ == "__main__":
    unittest.main()
