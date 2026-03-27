from __future__ import annotations

import argparse
import json
from pathlib import Path

import requests

from app.core.config import settings


def model_status() -> str:
    try:
        response = requests.get(f"{settings.llm_base_url}/models".replace("/v1/models", "/v1/models"), timeout=5)
        return f"reachable ({response.status_code})"
    except Exception as exc:
        return f"unreachable ({exc})"


def functional_lines(summary: dict) -> list[str]:
    lines = ["## 功能完整性结果", ""]
    for item in summary.get("functional_results", []):
        lines.append(f"- `{item['status']}` `{item['name']}`: {item['details']}")
    if len(lines) == 2:
        lines.append("- 无功能测试结果。")
    lines.append("")
    return lines


def performance_lines(summary: dict) -> list[str]:
    performance = summary.get("performance", {})
    lines = ["## 性能测试结果", ""]
    for group in performance.get("groups", []):
        lines.extend(
            [
                f"### 并发组 `{group['group_name']}`",
                "",
                f"- Concurrency: `{group['concurrency']}`",
                f"- Requested games: `{group['requested_games']}`",
                f"- Completed games: `{group['completed_games']}`",
                f"- Unfinished games: `{group['unfinished_games']}`",
                f"- Completion rate: `{group['completion_rate']}`",
                f"- Avg total game ms: `{group['avg_total_game_ms']}`",
                f"- P50 total game ms: `{group['p50_total_game_ms']}`",
                f"- P95 total game ms: `{group['p95_total_game_ms']}`",
                f"- Avg invocation ms: `{group['avg_invocation_ms']}`",
                f"- P95 provider latency ms: `{group['p95_provider_latency_ms']}`",
                f"- Fallback rate: `{group['fallback_rate']}`",
                f"- Invalid action rate: `{group['invalid_action_rate']}`",
                f"- Avg events: `{group['avg_event_count']}`",
                f"- Avg invocations: `{group['avg_invocation_count']}`",
                f"- Failure types: `{group['failure_type_breakdown']}`",
                f"- Top hotspots: `{group['top_hotspots']}`",
                "",
            ]
        )
    aggregate = performance.get("aggregate")
    if aggregate:
        lines.extend(
            [
                "### 全局汇总",
                "",
                f"- Total groups: `{aggregate['groups']}`",
                f"- Total requested games: `{aggregate['requested_games']}`",
                f"- Total completed games: `{aggregate['completed_games']}`",
                f"- Overall completion rate: `{aggregate['completion_rate']}`",
                f"- Overall avg total game ms: `{aggregate['avg_total_game_ms']}`",
                f"- Overall avg invocation ms: `{aggregate['avg_invocation_ms']}`",
                f"- Overall fallback rate: `{aggregate['fallback_rate']}`",
                f"- Overall invalid action rate: `{aggregate['invalid_action_rate']}`",
                "",
            ]
        )
    return lines


def issue_lines(summary: dict) -> list[str]:
    analysis = summary.get("analysis", {})
    sections = [
        ("Agent 执行表现", analysis.get("agent_execution", [])),
        ("系统问题", analysis.get("system_issues", [])),
        ("性能热点", analysis.get("performance_hotspots", [])),
    ]
    lines = ["## 主要问题分析", ""]
    for title, items in sections:
        lines.append(f"### {title}")
        lines.append("")
        if items:
            lines.extend(f"- {item}" for item in items)
        else:
            lines.append("- 无")
        lines.append("")
    return lines


def conclusion_lines(summary: dict) -> list[str]:
    conclusion = summary.get("conclusion", {})
    return [
        "## 结论",
        "",
        f"- Demo readiness: `{conclusion.get('demo_readiness', 'unknown')}`",
        f"- Primary risk: {conclusion.get('primary_risk', '未提供')}",
        f"- Next priority: {conclusion.get('next_priority', '未提供')}",
        "",
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate experiment report from summary JSON.")
    parser.add_argument("summary_path")
    parser.add_argument("--output", default="docs/reports/v1_demo_report.md")
    args = parser.parse_args()

    summary = json.loads(Path(args.summary_path).read_text(encoding="utf-8"))
    lines = [
        "# openAvalon V1 Demo 测试报告",
        "",
        "## 测试环境",
        "",
        f"- Date: `{summary.get('generated_at', '')}`",
        f"- LLM base URL: `{summary.get('llm_base_url', settings.llm_base_url)}`",
        f"- Model: `{summary.get('llm_model', settings.llm_model)}`",
        f"- Backend port: `{summary.get('backend_port', settings.backend_port)}`",
        f"- Agent max retries: `{summary.get('agent_max_retries', '')}`",
        f"- LLM max tokens: `{summary.get('llm_max_tokens', '')}`",
        f"- Concurrency mode: `{summary.get('concurrency_mode', 'multi_process')}`",
        f"- Sample scale: `{summary.get('sample_scale', 'medium')}`",
        f"- Local sglang status at report time: {model_status()}",
        "",
    ]
    lines.extend(functional_lines(summary))
    lines.extend(performance_lines(summary))
    lines.extend(issue_lines(summary))
    lines.extend(conclusion_lines(summary))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
