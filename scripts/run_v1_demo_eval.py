from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import datetime, UTC
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "artifacts" / "experiments"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = max(0, min(len(sorted_values) - 1, round((len(sorted_values) - 1) * p)))
    return round(sorted_values[index], 3)


def mean_or_zero(values: list[float]) -> float:
    return round(mean(values), 3) if values else 0.0


def run_command(command: list[str], env: dict[str, str]) -> tuple[int, str, str]:
    process = subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=True)
    return process.returncode, process.stdout, process.stderr


def functional_result(name: str, status: str, details: str, artifacts: dict | None = None) -> dict:
    return {
        "name": name,
        "status": status,
        "details": details,
        "artifacts": artifacts or {},
    }


def run_functional_checks(output_dir: Path, env: dict[str, str]) -> list[dict]:
    results: list[dict] = []

    code, stdout, stderr = run_command([sys.executable, "-m", "pytest", "-q"], env)
    if code == 0:
        results.append(functional_result("pytest", "pass", stdout.strip() or "pytest passed"))
    else:
        details = stderr.strip() or stdout.strip() or "pytest failed"
        results.append(functional_result("pytest", "fail", details))

    single_game_output = output_dir / "functional_single_game.json"
    verify_cmd = [
        sys.executable,
        "scripts/verify_single_game.py",
        "--reset-db",
        "--seed",
        "1",
        "--output",
        str(single_game_output),
    ]
    code, stdout, stderr = run_command(verify_cmd, env | {"OPENAVALON_DATABASE_URL": f"sqlite:///{output_dir / 'functional_single_game.db'}"})
    if code != 0:
        details = stderr.strip() or stdout.strip() or "single game verification failed"
        results.append(functional_result("single_game_verify", "fail", details))
    else:
        payload = json.loads(single_game_output.read_text(encoding="utf-8"))
        verification = payload["verification"]
        status = "pass" if verification["all_checks_passed"] else "fail"
        details = (
            f"game_id={verification['game_id']} status={verification['status']} "
            f"phase={verification['phase']} winner={verification['winner']} "
            f"event_count={verification['event_count']}"
        )
        results.append(functional_result("single_game_verify", status, details, {"path": str(single_game_output)}))

    experiment_output = output_dir / "functional_batch_summary.json"
    batch_cmd = [
        sys.executable,
        "scripts/run_experiment.py",
        "--games",
        "3",
        "--player-count",
        "5",
        "--seed-start",
        "1",
        "--seed-count",
        "2",
        "--reset-db",
        "--output",
        str(experiment_output),
    ]
    code, stdout, stderr = run_command(batch_cmd, env | {"OPENAVALON_DATABASE_URL": f"sqlite:///{output_dir / 'functional_batch.db'}"})
    if code != 0:
        details = stderr.strip() or stdout.strip() or "batch experiment failed"
        results.append(functional_result("batch_experiment", "fail", details))
        return results

    batch_payload = json.loads(experiment_output.read_text(encoding="utf-8"))
    summary = batch_payload["summary_json"]
    batch_status = "pass" if summary.get("games_completed") == 3 else "fail"
    batch_details = (
        f"games_completed={summary.get('games_completed')} "
        f"fallback_rate={summary.get('fallback_rate')} "
        f"invalid_action_rate={summary.get('invalid_action_rate')}"
    )
    results.append(functional_result("batch_experiment", batch_status, batch_details, {"path": str(experiment_output)}))

    report_output = output_dir / "functional_report.md"
    report_cmd = [sys.executable, "scripts/generate_report.py", str(output_dir / "functional_eval_summary.json"), "--output", str(report_output)]
    functional_summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "llm_base_url": env.get("OPENAVALON_LLM_BASE_URL", ""),
        "llm_model": env.get("OPENAVALON_LLM_MODEL", ""),
        "backend_port": env.get("OPENAVALON_BACKEND_PORT", "8010"),
        "concurrency_mode": "single_process_functional",
        "sample_scale": "functional_smoke",
        "functional_results": results,
        "performance": {},
        "analysis": {"agent_execution": [], "system_issues": [], "performance_hotspots": []},
        "conclusion": {},
    }
    functional_summary_path = output_dir / "functional_eval_summary.json"
    functional_summary_path.write_text(json.dumps(functional_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    code, stdout, stderr = run_command(report_cmd, env)
    report_status = "pass" if code == 0 and report_output.exists() else "fail"
    report_details = stderr.strip() or stdout.strip() or f"report generated at {report_output}"
    results.append(functional_result("report_generation", report_status, report_details, {"path": str(report_output)}))
    return results


def distribute_games(total_games: int, concurrency: int) -> list[int]:
    base = total_games // concurrency
    remainder = total_games % concurrency
    return [base + (1 if idx < remainder else 0) for idx in range(concurrency)]


def run_worker(group_dir: Path, env: dict[str, str], concurrency: int, worker_index: int, games: int, seed_start: int, seed_count: int) -> dict:
    worker_output = group_dir / f"worker_{worker_index}.json"
    worker_db = group_dir / f"worker_{worker_index}.db"
    worker_env = env | {"OPENAVALON_DATABASE_URL": f"sqlite:///{worker_db}"}
    command = [
        sys.executable,
        "scripts/run_experiment.py",
        "--games",
        str(games),
        "--player-count",
        "5",
        "--seed-start",
        str(seed_start),
        "--seed-count",
        str(seed_count),
        "--reset-db",
        "--output",
        str(worker_output),
    ]
    returncode, stdout, stderr = run_command(command, worker_env)
    payload = {
        "worker_index": worker_index,
        "concurrency": concurrency,
        "requested_games": games,
        "seed_start": seed_start,
        "seed_count": seed_count,
        "returncode": returncode,
        "stdout": stdout.strip(),
        "stderr": stderr.strip(),
        "output_path": str(worker_output),
    }
    if returncode == 0 and worker_output.exists():
        payload["result"] = json.loads(worker_output.read_text(encoding="utf-8"))
    return payload


def aggregate_group(group_name: str, concurrency: int, requested_games: int, worker_results: list[dict]) -> dict:
    all_games: list[dict] = []
    failure_type_breakdown: Counter[str] = Counter()
    completed_games = 0
    worker_failures = 0

    for worker in worker_results:
        result = worker.get("result")
        if not result:
            worker_failures += worker["requested_games"]
            failure_type_breakdown["worker_process_failed"] += worker["requested_games"]
            continue
        for game in result.get("game_summaries", []):
            all_games.append(game)
            flags = game.get("issue_flags_json", []) or []
            if flags:
                failure_type_breakdown.update(flags)
            if "unfinished_game" not in flags:
                completed_games += 1

    unfinished_games = requested_games - completed_games
    if unfinished_games > worker_failures:
        failure_type_breakdown["unfinished_game"] += unfinished_games - worker_failures

    total_game_ms = [game.get("total_game_ms", 0.0) for game in all_games]
    avg_invocation_ms = [game.get("avg_invocation_ms", 0.0) for game in all_games]
    event_counts = [game.get("event_count", 0) for game in all_games]
    invocation_counts = [game.get("invocation_count", 0) for game in all_games]
    provider_p95_values = []
    perf_rollup: dict[str, list[float]] = {}
    fallback_numerator = 0
    invalid_numerator = 0
    invocation_denominator = 0
    for game in all_games:
        fallback_numerator += game.get("fallback_count", 0)
        invalid_numerator += game.get("invalid_action_count", 0)
        invocation_denominator += game.get("invocation_count", 0)
        perf_json = game.get("perf_json", {})
        provider = perf_json.get("llm.provider.complete")
        if provider:
            provider_p95_values.append(provider.get("p95_ms", 0.0))
        for module, metrics in perf_json.items():
            perf_rollup.setdefault(module, []).append(metrics.get("avg_ms", 0.0))
    top_hotspots = sorted(
        ({"module": module, "avg_ms": mean_or_zero(values)} for module, values in perf_rollup.items()),
        key=lambda item: item["avg_ms"],
        reverse=True,
    )[:3]

    return {
        "group_name": group_name,
        "concurrency": concurrency,
        "requested_games": requested_games,
        "completed_games": completed_games,
        "unfinished_games": unfinished_games,
        "completion_rate": round(completed_games / requested_games, 4) if requested_games else 0.0,
        "avg_total_game_ms": mean_or_zero(total_game_ms),
        "p50_total_game_ms": percentile(total_game_ms, 0.5),
        "p95_total_game_ms": percentile(total_game_ms, 0.95),
        "avg_invocation_ms": mean_or_zero(avg_invocation_ms),
        "p95_provider_latency_ms": percentile(provider_p95_values, 0.95),
        "fallback_rate": round(fallback_numerator / invocation_denominator, 4) if invocation_denominator else 0.0,
        "invalid_action_rate": round(invalid_numerator / invocation_denominator, 4) if invocation_denominator else 0.0,
        "avg_event_count": mean_or_zero(event_counts),
        "avg_invocation_count": mean_or_zero(invocation_counts),
        "total_fallback_count": fallback_numerator,
        "total_invalid_action_count": invalid_numerator,
        "total_invocation_count": invocation_denominator,
        "failure_type_breakdown": dict(failure_type_breakdown),
        "top_hotspots": top_hotspots,
        "workers": worker_results,
    }


def run_performance(output_dir: Path, env: dict[str, str], concurrency_values: list[int], games_per_group: int, seed_start: int, seed_count: int) -> dict:
    groups = []
    for concurrency in concurrency_values:
        group_dir = output_dir / f"performance_c{concurrency}"
        group_dir.mkdir(parents=True, exist_ok=True)
        worker_game_counts = distribute_games(games_per_group, concurrency)
        processes = []
        for worker_index, worker_games in enumerate(worker_game_counts):
            worker_seed_start = seed_start + (worker_index * seed_count)
            worker_output = group_dir / f"worker_{worker_index}.json"
            worker_db = group_dir / f"worker_{worker_index}.db"
            worker_env = os.environ.copy()
            worker_env.update(env)
            worker_env["OPENAVALON_DATABASE_URL"] = f"sqlite:///{worker_db}"
            command = [
                sys.executable,
                "scripts/run_experiment.py",
                "--games",
                str(worker_games),
                "--player-count",
                "5",
                "--seed-start",
                str(worker_seed_start),
                "--seed-count",
                str(seed_count),
                "--reset-db",
                "--output",
                str(worker_output),
            ]
            processes.append(
                (
                    worker_index,
                    worker_games,
                    worker_seed_start,
                    worker_output,
                    subprocess.Popen(command, cwd=ROOT, env=worker_env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE),
                )
            )
        worker_results = []
        for worker_index, worker_games, worker_seed_start, worker_output, process in processes:
            stdout, stderr = process.communicate()
            payload = {
                "worker_index": worker_index,
                "concurrency": concurrency,
                "requested_games": worker_games,
                "seed_start": worker_seed_start,
                "seed_count": seed_count,
                "returncode": process.returncode,
                "stdout": (stdout or "").strip(),
                "stderr": (stderr or "").strip(),
                "output_path": str(worker_output),
            }
            if process.returncode == 0 and worker_output.exists():
                payload["result"] = json.loads(worker_output.read_text(encoding="utf-8"))
            worker_results.append(payload)

        group_name = {2: "low", 4: "medium", 6: "high"}.get(concurrency, f"c{concurrency}")
        groups.append(aggregate_group(group_name, concurrency, games_per_group, worker_results))

    total_requested = sum(group["requested_games"] for group in groups)
    total_completed = sum(group["completed_games"] for group in groups)
    all_total_game_ms = [group["avg_total_game_ms"] for group in groups if group["avg_total_game_ms"]]
    all_avg_invocation_ms = [group["avg_invocation_ms"] for group in groups if group["avg_invocation_ms"]]
    fallback_weighted_num = sum(group["total_fallback_count"] for group in groups)
    invalid_weighted_num = sum(group["total_invalid_action_count"] for group in groups)
    fallback_weighted_den = sum(group["total_invocation_count"] for group in groups)
    failure_types = Counter()
    for group in groups:
        failure_types.update(group["failure_type_breakdown"])

    return {
        "groups": groups,
        "aggregate": {
            "groups": len(groups),
            "requested_games": total_requested,
            "completed_games": total_completed,
            "completion_rate": round(total_completed / total_requested, 4) if total_requested else 0.0,
            "avg_total_game_ms": mean_or_zero(all_total_game_ms),
            "avg_invocation_ms": mean_or_zero(all_avg_invocation_ms),
            "fallback_rate": round(fallback_weighted_num / fallback_weighted_den, 4) if fallback_weighted_den else 0.0,
            "invalid_action_rate": round(invalid_weighted_num / fallback_weighted_den, 4) if fallback_weighted_den else 0.0,
            "failure_type_breakdown": dict(failure_types),
        },
    }


def build_analysis(functional_results: list[dict], performance: dict) -> dict:
    agent_execution = []
    system_issues = []
    performance_hotspots = []

    if any(item["status"] == "fail" for item in functional_results):
        system_issues.append("功能完整性存在失败项，需要先修复正确性问题再扩大实验规模。")
    if any(item["status"] == "pass_with_warning" for item in functional_results):
        system_issues.append("功能测试存在 warning，当前 demo 可演示但仍有边界风险。")

    aggregate = performance.get("aggregate", {})
    if aggregate.get("fallback_rate", 0) > 0:
        agent_execution.append(f"并发测试出现 fallback，整体 fallback rate={aggregate['fallback_rate']}。")
    else:
        agent_execution.append("并发测试中未观察到 fallback，tool-calling 动作执行保持稳定。")
    if aggregate.get("invalid_action_rate", 0) > 0:
        agent_execution.append(f"并发测试中存在 invalid action，整体 invalid action rate={aggregate['invalid_action_rate']}。")
    else:
        agent_execution.append("并发测试中未观察到 invalid action。")

    group_hotspots = Counter()
    for group in performance.get("groups", []):
        for hotspot in group.get("top_hotspots", []):
            group_hotspots[hotspot["module"]] += 1
    if group_hotspots:
        performance_hotspots.extend(
            f"{module} 在 {count} 个并发组进入 top hotspots。"
            for module, count in group_hotspots.most_common(3)
        )
    for group in performance.get("groups", []):
        if group["completion_rate"] < 1.0:
            system_issues.append(
                f"并发组 {group['group_name']} 完成率为 {group['completion_rate']}，失败类型={group['failure_type_breakdown']}。"
            )
        if group["p95_provider_latency_ms"] > 2000:
            performance_hotspots.append(
                f"并发组 {group['group_name']} 的 provider P95 latency 为 {group['p95_provider_latency_ms']} ms。"
            )

    return {
        "agent_execution": agent_execution,
        "system_issues": system_issues,
        "performance_hotspots": performance_hotspots,
    }


def build_conclusion(functional_results: list[dict], performance: dict) -> dict:
    any_fail = any(item["status"] == "fail" for item in functional_results)
    aggregate = performance.get("aggregate", {})
    if any_fail or aggregate.get("completion_rate", 0) < 1.0:
        readiness = "needs_fix"
    elif aggregate.get("avg_total_game_ms", 0) > 90000:
        readiness = "demo_with_warning"
    else:
        readiness = "demo_ready"

    failure_types = aggregate.get("failure_type_breakdown", {})
    if failure_types:
        primary_risk = f"并发实验存在失败类型：{failure_types}"
    else:
        primary_risk = "主要风险仍是模型推理串行带来的总局时长与高并发下的 latency 抬升。"

    next_priority = "优先优化 discussion token 开销与 provider 调用耗时，再扩大样本规模。"
    return {
        "demo_readiness": readiness,
        "primary_risk": primary_risk,
        "next_priority": next_priority,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run functional and concurrent performance evaluation for openAvalon V1 demo.")
    parser.add_argument("--llm-base-url", default=os.getenv("OPENAVALON_LLM_BASE_URL", "http://localhost:8000/v1"))
    parser.add_argument("--llm-model", default=os.getenv("OPENAVALON_LLM_MODEL", "default"))
    parser.add_argument("--backend-port", default=os.getenv("OPENAVALON_BACKEND_PORT", "8010"))
    parser.add_argument("--agent-max-retries", default=os.getenv("OPENAVALON_AGENT_MAX_RETRIES", "1"))
    parser.add_argument("--llm-max-tokens", default=os.getenv("OPENAVALON_LLM_MAX_TOKENS", "160"))
    parser.add_argument("--concurrency", default="2,4,6")
    parser.add_argument("--games-per-group", type=int, default=12)
    parser.add_argument("--seed-start", type=int, default=1)
    parser.add_argument("--seed-count", type=int, default=3)
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    output_dir = Path(args.output_dir) if args.output_dir else DEFAULT_OUTPUT_DIR / f"v1_demo_eval_{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONPATH"] = "backend"
    env["OPENAVALON_LLM_BASE_URL"] = args.llm_base_url
    env["OPENAVALON_LLM_MODEL"] = args.llm_model
    env["OPENAVALON_BACKEND_PORT"] = str(args.backend_port)
    env["OPENAVALON_AGENT_MAX_RETRIES"] = str(args.agent_max_retries)
    env["OPENAVALON_LLM_MAX_TOKENS"] = str(args.llm_max_tokens)

    functional_results = run_functional_checks(output_dir, env)
    concurrency_values = [int(item) for item in args.concurrency.split(",") if item.strip()]
    performance = run_performance(output_dir, env, concurrency_values, args.games_per_group, args.seed_start, args.seed_count)
    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "llm_base_url": args.llm_base_url,
        "llm_model": args.llm_model,
        "backend_port": str(args.backend_port),
        "agent_max_retries": str(args.agent_max_retries),
        "llm_max_tokens": str(args.llm_max_tokens),
        "concurrency_mode": "multi_process_independent_games",
        "sample_scale": "medium",
        "functional_results": functional_results,
        "performance": performance,
    }
    summary["analysis"] = build_analysis(functional_results, performance)
    summary["conclusion"] = build_conclusion(functional_results, performance)

    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    report_path = ROOT / "docs" / "reports" / "v1_demo_report.md"
    report_cmd = [sys.executable, "scripts/generate_report.py", str(summary_path), "--output", str(report_path)]
    code, stdout, stderr = run_command(report_cmd, env)
    if code != 0:
        raise SystemExit(stderr or stdout or "failed to generate report")

    print(json.dumps({"summary_path": str(summary_path), "report_path": str(report_path)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
