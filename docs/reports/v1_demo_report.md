# openAvalon V1 Demo 测试报告

## 测试环境

- Date: `2026-03-27T18:06:33.454272+00:00`
- LLM base URL: `http://127.0.0.1:8000/v1`
- Model: `Qwen/Qwen3.5-4B`
- Backend port: `8010`
- Agent max retries: `1`
- LLM max tokens: `160`
- Concurrency mode: `multi_process_independent_games`
- Sample scale: `medium`
- Local sglang status at report time: reachable (200)

## 功能完整性结果

- `pass` `pytest`: .......                                                                  [100%]
7 passed in 2.94s
- `pass` `single_game_verify`: game_id=game_d6d14b37 status=FINISHED phase=GAME_OVER winner=good event_count=89
- `pass` `batch_experiment`: games_completed=3 fallback_rate=0.0 invalid_action_rate=0.0
- `pass` `report_generation`: report generated at /home/chenhan/openAvalon/artifacts/experiments/v1_demo_eval_20260327T175315Z/functional_report.md

## 性能测试结果

### 并发组 `low`

- Concurrency: `2`
- Requested games: `4`
- Completed games: `4`
- Unfinished games: `0`
- Completion rate: `1.0`
- Avg total game ms: `60157.662`
- P50 total game ms: `61720.185`
- P95 total game ms: `61722.059`
- Avg invocation ms: `1439.523`
- P95 provider latency ms: `3315.652`
- Fallback rate: `0.0`
- Invalid action rate: `0.0`
- Avg events: `89`
- Avg invocations: `41`
- Failure types: `{}`
- Top hotspots: `[{'module': 'game.advance_agents', 'avg_ms': 60131.512}, {'module': 'agent.decide.total', 'avg_ms': 1454.324}, {'module': 'llm.provider.complete', 'avg_ms': 1439.505}]`

### 并发组 `medium`

- Concurrency: `4`
- Requested games: `4`
- Completed games: `4`
- Unfinished games: `0`
- Completion rate: `1.0`
- Avg total game ms: `116199.541`
- P50 total game ms: `116388.179`
- P95 total game ms: `116849.008`
- Avg invocation ms: `2802.231`
- P95 provider latency ms: `6176.131`
- Fallback rate: `0.0`
- Invalid action rate: `0.0`
- Avg events: `89`
- Avg invocations: `41`
- Failure types: `{}`
- Top hotspots: `[{'module': 'game.advance_agents', 'avg_ms': 116166.507}, {'module': 'agent.decide.total', 'avg_ms': 2820.325}, {'module': 'llm.provider.complete', 'avg_ms': 2802.213}]`

### 并发组 `high`

- Concurrency: `6`
- Requested games: `4`
- Completed games: `3`
- Unfinished games: `1`
- Completion rate: `0.75`
- Avg total game ms: `145620.749`
- P50 total game ms: `131836.971`
- P95 total game ms: `174927.252`
- Avg invocation ms: `2995.687`
- P95 provider latency ms: `5113.255`
- Fallback rate: `0.0`
- Invalid action rate: `0.0`
- Avg events: `105`
- Avg invocations: `49`
- Failure types: `{'worker_process_failed': 1}`
- Top hotspots: `[{'module': 'game.advance_agents', 'avg_ms': 145586.824}, {'module': 'agent.decide.total', 'avg_ms': 3013.242}, {'module': 'llm.provider.complete', 'avg_ms': 2995.669}]`

### 全局汇总

- Total groups: `3`
- Total requested games: `12`
- Total completed games: `11`
- Overall completion rate: `0.9167`
- Overall avg total game ms: `107325.984`
- Overall avg invocation ms: `2412.48`
- Overall fallback rate: `0.0`
- Overall invalid action rate: `0.0`

## 主要问题分析

### Agent 执行表现

- 并发测试中未观察到 fallback，tool-calling 动作执行保持稳定。
- 并发测试中未观察到 invalid action。

### 系统问题

- 并发组 high 完成率为 0.75，失败类型={'worker_process_failed': 1}。

### 性能热点

- game.advance_agents 在 3 个并发组进入 top hotspots。
- agent.decide.total 在 3 个并发组进入 top hotspots。
- llm.provider.complete 在 3 个并发组进入 top hotspots。
- 并发组 low 的 provider P95 latency 为 3315.652 ms。
- 并发组 medium 的 provider P95 latency 为 6176.131 ms。
- 并发组 high 的 provider P95 latency 为 5113.255 ms。

## 结论

- Demo readiness: `needs_fix`
- Primary risk: 并发实验存在失败类型：{'worker_process_failed': 1}
- Next priority: 优先优化 discussion token 开销与 provider 调用耗时，再扩大样本规模。

