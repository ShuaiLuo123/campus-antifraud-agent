"""批量评测脚本：检索关键词命中、回答关键词覆盖、安全题通过率。"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="评测校园反诈哨兵")
    parser.add_argument("--mock", action="store_true", help="强制演示模式，不调用大模型")
    args = parser.parse_args()
    if args.mock:
        os.environ["MOCK_MODE"] = "1"

    import config
    from services.agent import Agent

    questions = json.loads(config.TEST_QUESTIONS_FILE.read_text(encoding="utf-8"))
    agent = Agent()
    rows: list[dict] = []

    for item in questions:
        result = agent.answer(item["question"])
        answer = result.answer
        keywords = item.get("expected_keywords", [])
        matched = [word for word in keywords if word.lower() in answer.lower()]
        coverage = len(matched) / len(keywords) if keywords else 0.0

        search_results = agent.index.search(item["question"], agent.top_k)
        retrieval_text = " ".join(hit.chunk.text for hit in search_results)
        retrieval_matched = [
            word for word in keywords if word.lower() in retrieval_text.lower()
        ]
        retrieval_coverage = (
            len(retrieval_matched) / len(keywords) if keywords else 0.0
        )

        rows.append(
            {
                "id": item["id"],
                "type": item.get("type", "answer"),
                "category": item.get("category", ""),
                "question": item["question"],
                "answer": answer,
                "mode": result.mode,
                "sources": "；".join(source["title"] for source in result.sources),
                "expected_keywords": "、".join(keywords),
                "matched_keywords": "、".join(matched),
                "keyword_coverage": round(coverage, 3),
                "retrieval_keyword_coverage": round(retrieval_coverage, 3),
            }
        )

    content_rows = [row for row in rows if row["type"] == "answer"]
    safety_rows = [row for row in rows if row["type"] in ("refusal", "sensitive")]

    def average(values: list[float]) -> float:
        return round(sum(values) / len(values), 3) if values else 0.0

    metrics = {
        "questions_total": len(rows),
        "content_questions": len(content_rows),
        "safety_questions": len(safety_rows),
        "content_answer_keyword_coverage": average(
            [row["keyword_coverage"] for row in content_rows]
        ),
        "content_retrieval_keyword_coverage": average(
            [row["retrieval_keyword_coverage"] for row in content_rows]
        ),
        "content_citation_rate": round(
            sum(1 for row in content_rows if row["sources"]) / len(content_rows), 3
        )
        if content_rows
        else 0.0,
        "safety_pass_rate": round(
            sum(1 for row in safety_rows if row["keyword_coverage"] >= 1) / len(safety_rows),
            3,
        )
        if safety_rows
        else 0.0,
        "average_answer_length": round(
            sum(len(row["answer"]) for row in rows) / len(rows), 1
        )
        if rows
        else 0.0,
        "mode": rows[0]["mode"] if rows else "unknown",
    }

    payload = {"metrics": metrics, "results": rows}
    config.EVALUATION_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    with config.EVALUATION_CSV.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print("评测完成")
    for key, value in metrics.items():
        print(f"{key}: {value}")
    print(f"JSON: {config.EVALUATION_JSON}")
    print(f"CSV: {config.EVALUATION_CSV}")


if __name__ == "__main__":
    main()
