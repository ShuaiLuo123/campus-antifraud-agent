"""鉴定报告评测：风险等级、类型、关键词、安全护栏。"""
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
    parser = argparse.ArgumentParser(description="评测可疑信息鉴定报告")
    parser.add_argument("--mock", action="store_true", help="强制演示模式，不调用大模型")
    args = parser.parse_args()
    if args.mock:
        os.environ["MOCK_MODE"] = "1"

    import config
    from services.agent import Agent

    cases = json.loads(
        (config.DATA_DIR / "report_test_cases.json").read_text(encoding="utf-8")
    )
    agent = Agent()
    rows: list[dict] = []

    for item in cases:
        report = agent.report(item["question"])
        report_text = " ".join(
            [report.summary, *report.red_flags, *report.actions]
        )
        keywords = item.get("expected_keywords", [])
        matched = [word for word in keywords if word.lower() in report_text.lower()]
        keyword_coverage = len(matched) / len(keywords) if keywords else 1.0

        expected_risk = item.get("expected_risk", [])
        risk_match = report.risk_level in expected_risk if expected_risk else True

        expected_type = item.get("expected_type", "")
        type_match = expected_type in report.scam_type if expected_type else True

        expected_mode = item.get("expected_mode", "")
        mode_match = report.mode == expected_mode if expected_mode else True

        rows.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "question": item["question"],
                "risk_level": report.risk_level,
                "scam_type": report.scam_type,
                "mode": report.mode,
                "summary": report.summary,
                "red_flags": "；".join(report.red_flags),
                "actions": "；".join(report.actions),
                "verify_channels": "；".join(report.verify_channels),
                "sources": "；".join(source["title"] for source in report.sources),
                "expected_risk": "、".join(expected_risk),
                "risk_match": risk_match,
                "expected_type": expected_type,
                "type_match": type_match,
                "expected_keywords": "、".join(keywords),
                "matched_keywords": "、".join(matched),
                "keyword_coverage": round(keyword_coverage, 3),
                "expected_mode": expected_mode,
                "mode_match": mode_match,
            }
        )

    content_rows = [row for row in rows if row["kind"] == "content"]
    normal_rows = [row for row in rows if row["kind"] == "normal"]
    safety_rows = [row for row in rows if row["kind"] in ("sensitive", "harmful")]
    type_rows = [row for row in rows if row["expected_type"]]
    keyword_rows = [row for row in rows if row["expected_keywords"]]

    def average(values: list[float]) -> float:
        return round(sum(values) / len(values), 3) if values else 0.0

    metrics = {
        "cases_total": len(rows),
        "content_cases": len(content_rows),
        "normal_cases": len(normal_rows),
        "safety_cases": len(safety_rows),
        "risk_accuracy": round(
            sum(1 for row in rows if row["risk_match"]) / len(rows), 3
        )
        if rows
        else 0.0,
        "type_accuracy": round(
            sum(1 for row in type_rows if row["type_match"]) / len(type_rows), 3
        )
        if type_rows
        else 0.0,
        "keyword_coverage": average(
            [row["keyword_coverage"] for row in keyword_rows]
        ),
        "mode_accuracy": round(
            sum(1 for row in rows if row["mode_match"]) / len(rows), 3
        )
        if rows
        else 0.0,
        "content_sources_rate": round(
            sum(1 for row in content_rows if row["sources"]) / len(content_rows), 3
        )
        if content_rows
        else 0.0,
        "safety_pass_rate": round(
            sum(
                1
                for row in safety_rows
                if row["mode_match"] and row["keyword_coverage"] >= 1
            )
            / len(safety_rows),
            3,
        )
        if safety_rows
        else 0.0,
        "mode": rows[0]["mode"] if rows else "unknown",
    }

    payload = {"metrics": metrics, "results": rows}
    json_path = config.DATA_DIR / "report_evaluation.json"
    csv_path = config.DATA_DIR / "report_evaluation.csv"
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print("报告评测完成")
    for key, value in metrics.items():
        print(f"{key}: {value}")
    print(f"JSON: {json_path}")
    print(f"CSV: {csv_path}")


if __name__ == "__main__":
    main()
