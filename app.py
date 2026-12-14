"""Flask 入口：聊天页面 + 知识库接口。"""
from __future__ import annotations

import logging
import re
from dataclasses import asdict

from flask import Flask, jsonify, render_template, request

import config
from services import drill
from services.agent import Agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH
    app.json.ensure_ascii = False
    agent = Agent()
    app.extensions["agent"] = agent

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/")
    def index():
        mock_mode = config.MOCK_MODE or not config.LLM_API_KEY
        docs = {chunk.source_file for chunk in agent.chunks}
        return render_template(
            "index.html",
            mock_mode=mock_mode,
            model=config.LLM_MODEL,
            knowledge_docs=len(docs),
            knowledge_chunks=agent.chunk_count,
        )

    @app.get("/knowledge")
    def knowledge_page():
        return render_template("knowledge.html")

    @app.get("/api/health")
    def api_health():
        mock_mode = config.MOCK_MODE or not config.LLM_API_KEY
        docs = {chunk.source_file for chunk in agent.chunks}
        return jsonify(
            {
                "status": "ok",
                "mode": "mock" if mock_mode else "llm",
                "model": "mock" if mock_mode else config.LLM_MODEL,
                "knowledge_docs": len(docs),
                "knowledge_chunks": agent.chunk_count,
            }
        )

    @app.get("/api/knowledge")
    def api_knowledge():
        documents: dict[str, dict] = {}
        for chunk in agent.chunks:
            doc = documents.setdefault(
                chunk.source_file,
                {
                    "file": chunk.source_file,
                    "title": chunk.title,
                    "source_note": chunk.source_note,
                    "url": chunk.url,
                    "chunks": [],
                },
            )
            preview = re.sub(r"(?m)^#{1,6}\s*", "", chunk.text)
            doc["chunks"].append(
                preview if len(preview) <= 180 else preview[:180] + "…"
            )
        return jsonify({"documents": list(documents.values())})

    @app.post("/api/chat")
    def api_chat():
        payload = request.get_json(silent=True) or {}
        message = payload.get("message")
        if not isinstance(message, str) or not message.strip():
            return jsonify({"error": "请输入问题"}), 400
        if len(message) > config.MAX_MESSAGE_LENGTH:
            return jsonify(
                {"error": f"问题太长了，请控制在 {config.MAX_MESSAGE_LENGTH} 字以内"}
            ), 400

        raw_history = payload.get("history", [])
        history: list[dict[str, str]] = []
        if isinstance(raw_history, list):
            for item in raw_history[-6:]:
                if not isinstance(item, dict):
                    continue
                role = item.get("role")
                content = item.get("content")
                if role in ("user", "assistant") and isinstance(content, str) and content:
                    history.append({"role": role, "content": content[:1000]})

        result = agent.answer(message, history)
        return jsonify(
            {
                "answer": result.answer,
                "sources": result.sources,
                "mode": result.mode,
            }
        )

    @app.post("/api/report")
    def api_report():
        payload = request.get_json(silent=True) or {}
        message = payload.get("message")
        if not isinstance(message, str) or not message.strip():
            return jsonify({"error": "请粘贴需要鉴定的可疑信息"}), 400
        if len(message) > config.MAX_REPORT_LENGTH:
            return jsonify(
                {"error": f"内容太长了，请控制在 {config.MAX_REPORT_LENGTH} 字以内"}
            ), 400

        report = agent.report(message)
        return jsonify(asdict(report))

    @app.get("/api/drill/scenarios")
    def api_drill_scenarios():
        return jsonify({"scenarios": drill.get_scenarios()})

    @app.post("/api/drill")
    def api_drill():
        payload = request.get_json(silent=True) or {}
        scenario_id = payload.get("scenario")
        if not isinstance(scenario_id, str) or not scenario_id.strip():
            return jsonify({"error": "请选择一个陪练场景"}), 400

        end = payload.get("end") is True
        message = payload.get("message", "")
        if not isinstance(message, str):
            message = ""
        message = message.strip()
        if not end and not message:
            return jsonify({"error": "请输入你的回复"}), 400
        if len(message) > 500:
            return jsonify({"error": "回复太长了，请控制在 500 字以内"}), 400

        raw_history = payload.get("history", [])
        history: list[dict[str, str]] = []
        if isinstance(raw_history, list):
            for item in raw_history[-20:]:
                if not isinstance(item, dict):
                    continue
                role = item.get("role")
                content = item.get("content")
                if role in ("user", "scammer", "assistant") and isinstance(content, str) and content:
                    history.append({"role": role, "content": content[:1000]})

        result = agent.drill(scenario_id.strip(), history, message, end)
        return jsonify(asdict(result))

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify({"error": "请求内容过大"}), 413

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=False)
