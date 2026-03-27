# openAvalon V1 Demo 测试报告

## 测试环境

- Date: `2026-03-27T17:43:57.582811+00:00`
- LLM base URL: `http://127.0.0.1:8000/v1`
- Model: `Qwen/Qwen3.5-4B`
- Backend port: `8010`
- Agent max retries: ``
- LLM max tokens: ``
- Concurrency mode: `single_process_functional`
- Sample scale: `functional_smoke`
- Local sglang status at report time: reachable (200)

## 功能完整性结果

- `pass` `pytest`: .......                                                                  [100%]
7 passed in 2.85s
- `pass` `single_game_verify`: game_id=game_8fd360d4 status=FINISHED phase=GAME_OVER winner=good event_count=89
- `pass` `batch_experiment`: games_completed=3 fallback_rate=0.0 invalid_action_rate=0.0

## 性能测试结果

## 主要问题分析

### Agent 执行表现

- 无

### 系统问题

- 无

### 性能热点

- 无

## 结论

- Demo readiness: `unknown`
- Primary risk: 未提供
- Next priority: 未提供

