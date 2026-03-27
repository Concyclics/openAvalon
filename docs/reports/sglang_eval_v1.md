# sglang Eval V1

## Environment

- Date: 2026-03-27 UTC
- Backend target port: `8010`
- sglang target port: `8000`
- Model endpoint: `http://localhost:8000/v1`
- Model used for full-game verification: `Qwen/Qwen3.5-4B`
- Tool parsing flags on sglang:
  - `--reasoning-parser qwen3`
  - `--tool-call-parser qwen3_coder`
- Verification script:
  - `PYTHONPATH=backend OPENAVALON_DATABASE_URL=sqlite:////home/chenhan/openAvalon/artifacts/experiments/tool_verify_game.db OPENAVALON_LLM_BASE_URL=http://127.0.0.1:8000/v1 OPENAVALON_LLM_MODEL=Qwen/Qwen3.5-4B OPENAVALON_AGENT_MAX_RETRIES=1 OPENAVALON_LLM_MAX_TOKENS=160 python scripts/verify_single_game.py --reset-db --seed 1 --output artifacts/experiments/tool_verify_game/report.json`
- Test command: `PYTHONPATH=backend python -m pytest -q`
- Test result: `5 passed`

## What Changed

- Agent action execution no longer depends on JSON content parsing.
- Action phases now use OpenAI `tools/function-calling`:
  - `propose_team`
  - `cast_vote`
  - `submit_quest_action`
  - `choose_assassination_target`
- Discussion phase remains plain content and expects a compact JSON object with:
  - `reasoning_trace`
  - `speech`
  - `confidence`
- Invocation logs now retain:
  - raw provider response
  - parsed tool name and arguments
  - normalized internal action
  - fallback status

## Full Single-Game Verification

One real all-agent game completed end to end against local sglang.

- Run id: `run_222eb9a4`
- Game id: `game_c944a901`
- Final status: `FINISHED`
- Final phase: `GAME_OVER`
- Winner: `evil`
- Rounds played: `3`
- Total events: `89`
- Total agent invocations: `41`
- Fallback count: `0`
- Invalid action rate: `0.0`
- Replay consistency checks: `all passed`

Observed counts:

- Proposals: `3`
- Votes: `15`
- Quest actions: `7`
- Assassinations: `1`

## Replay Consistency Result

The verification pass confirmed that tool-call-derived actions, database state, and replay output were aligned.

- `team_proposed` events matched proposal rows
- `vote_revealed` events matched vote rounds
- `quest_result_revealed` events matched quest rounds
- `assassination_revealed` events matched assassination rows
- `game_over` was present
- replay event count matched `game_events`
- replay ended in a terminal event

## Agent Behavior Assessment

- Strengths
  - Tool-calling solved the previous semantic format instability for action phases in this test run.
  - The model completed proposal, vote, quest, and assassination steps without fallback.
  - End-to-end state progression reached `GAME_OVER` cleanly.
- Remaining weaknesses
  - Discussion text is still free-form and can be strategically weak or repetitive.
  - `game.advance_agents` remains a long serial critical path because every agent turn waits on model inference.
  - We only verified one complete game here; this proves correctness for the path, not broad statistical stability yet.

## Performance Snapshot

Top hotspots in the successful full-game run:

1. `game.advance_agents`: `37259.837 ms`
2. `agent.decide.total`: `895.927 ms` average
3. `llm.provider.complete`: `878.619 ms` average

Supporting timings:

- `visibility.build_game_stage`: `4.198 ms` average
- `agent.build_input`: `7.226 ms` average
- `event.emit`: `1.483 ms` average
- `llm.provider.complete` P95: `1655.922 ms`
- `agent.decide.total` P95: `1669.799 ms`

Interpretation:

- The dominant cost is still model latency.
- The orchestration loop is healthy now, but because it is synchronous, total wall time scales roughly with total agent decisions.
- State building and event writes are currently small compared with provider latency.

## Bugs Fixed During This Iteration

- Fixed the action execution path to prefer tool calls over content JSON for all action phases.
- Fixed prompt composition so phase/tool instructions are always preserved even when an agent profile provides a custom system prompt.
- Fixed retry handling to use configured `OPENAVALON_AGENT_MAX_RETRIES` instead of a hardcoded attempt count.
- Added `scripts/verify_single_game.py` to repeatedly verify a real single-game run and replay consistency.

## Remaining Risks

- Discussion-phase responses still depend on content formatting rather than a tool interface.
- Batch experiment throughput for `100+` games will still be limited by serial inference time.
- Broader robustness still needs a multi-seed verification pass to confirm low fallback and invalid-action rates remain stable.

## Next Steps

- Run the new verification script across multiple seeds and compare fallback and completion rates.
- Consider shortening discussion prompts or adding a speech template mode for faster eval runs.
- If throughput becomes the bottleneck, split “interactive mode” and “fast eval mode” with reduced speech verbosity and lower token budgets.
