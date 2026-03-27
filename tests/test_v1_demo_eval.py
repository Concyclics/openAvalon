from __future__ import annotations

import json
import subprocess
import sys

from scripts.run_v1_demo_eval import aggregate_group


def test_aggregate_group_metrics():
    worker_results = [
        {
            "worker_index": 0,
            "requested_games": 2,
            "result": {
                "game_summaries": [
                    {
                        "total_game_ms": 1000.0,
                        "avg_invocation_ms": 100.0,
                        "event_count": 20,
                        "invocation_count": 10,
                        "fallback_count": 0,
                        "invalid_action_count": 0,
                        "issue_flags_json": [],
                        "perf_json": {"llm.provider.complete": {"avg_ms": 100.0, "p95_ms": 150.0}},
                    },
                    {
                        "total_game_ms": 2000.0,
                        "avg_invocation_ms": 120.0,
                        "event_count": 25,
                        "invocation_count": 12,
                        "fallback_count": 1,
                        "invalid_action_count": 1,
                        "issue_flags_json": ["fallback_used"],
                        "perf_json": {"llm.provider.complete": {"avg_ms": 120.0, "p95_ms": 180.0}},
                    },
                ]
            },
        },
        {
            "worker_index": 1,
            "requested_games": 2,
            "returncode": 1,
        },
    ]

    group = aggregate_group("low", 2, 4, worker_results)

    assert group["completed_games"] == 2
    assert group["unfinished_games"] == 2
    assert group["completion_rate"] == 0.5
    assert group["avg_total_game_ms"] == 1500.0
    assert group["fallback_rate"] == round(1 / 22, 4)
    assert group["invalid_action_rate"] == round(1 / 22, 4)
    assert group["failure_type_breakdown"]["worker_process_failed"] == 2


def test_generate_report_supports_v1_demo_summary(tmp_path):
    summary_path = tmp_path / "summary.json"
    report_path = tmp_path / "report.md"
    summary_path.write_text(
        json.dumps(
            {
                "generated_at": "2026-03-28T00:00:00Z",
                "llm_base_url": "http://localhost:8000/v1",
                "llm_model": "demo-model",
                "backend_port": "8010",
                "concurrency_mode": "multi_process_independent_games",
                "sample_scale": "medium",
                "functional_results": [{"name": "pytest", "status": "pass", "details": "5 passed", "artifacts": {}}],
                "performance": {
                    "groups": [
                        {
                            "group_name": "low",
                            "concurrency": 2,
                            "requested_games": 12,
                            "completed_games": 12,
                            "unfinished_games": 0,
                            "completion_rate": 1.0,
                            "avg_total_game_ms": 1000.0,
                            "p50_total_game_ms": 900.0,
                            "p95_total_game_ms": 1500.0,
                            "avg_invocation_ms": 100.0,
                            "p95_provider_latency_ms": 180.0,
                            "fallback_rate": 0.0,
                            "invalid_action_rate": 0.0,
                            "avg_event_count": 50.0,
                            "avg_invocation_count": 40.0,
                            "failure_type_breakdown": {},
                            "top_hotspots": [{"module": "llm.provider.complete", "avg_ms": 100.0}],
                        }
                    ],
                    "aggregate": {
                        "groups": 1,
                        "requested_games": 12,
                        "completed_games": 12,
                        "completion_rate": 1.0,
                        "avg_total_game_ms": 1000.0,
                        "avg_invocation_ms": 100.0,
                        "fallback_rate": 0.0,
                        "invalid_action_rate": 0.0,
                        "failure_type_breakdown": {},
                    },
                },
                "analysis": {
                    "agent_execution": ["tool-calling stable"],
                    "system_issues": [],
                    "performance_hotspots": ["llm.provider.complete dominates latency"],
                },
                "conclusion": {
                    "demo_readiness": "demo_ready",
                    "primary_risk": "latency",
                    "next_priority": "optimize provider throughput",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [sys.executable, "scripts/generate_report.py", str(summary_path), "--output", str(report_path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    content = report_path.read_text(encoding="utf-8")
    assert "openAvalon V1 Demo 测试报告" in content
    assert "功能完整性结果" in content
    assert "性能测试结果" in content
