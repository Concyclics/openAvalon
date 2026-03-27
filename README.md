# openAvalon

Avalon Agent Arena prototype built with FastAPI, WebSocket, SQLite, Streamlit, and a local sglang-backed experiment path.

## Stack

- Backend: FastAPI + SQLAlchemy + SQLite
- Realtime: FastAPI WebSocket room broker
- Frontend: Streamlit multipage prototype
- Tests: pytest

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

Run the local sglang model server first on `localhost:8000`, then run the backend on `8010`:

```bash
uvicorn app.main:app --reload --app-dir backend --port 8010
```

The Streamlit prototype reads the backend from `http://localhost:8010` by default.

Run the Streamlit prototype:

```bash
streamlit run frontend/streamlit_app/Home.py
```

Run tests:

```bash
python -m pytest
```

Run a batch experiment:

```bash
PYTHONPATH=backend python scripts/run_experiment.py --games 100 --player-count 5 --seed-start 1 --seed-count 3
```

Run the V1 demo functional + concurrent performance evaluation:

```bash
PYTHONPATH=backend python scripts/run_v1_demo_eval.py --llm-base-url http://localhost:8000/v1 --llm-model Qwen/Qwen3.5-4B
```

Export one game's round-by-round logs as Markdown:

```bash
PYTHONPATH=backend python scripts/export_game_markdown.py --single-game-report artifacts/experiments/v1_demo_eval_20260327T175315Z/functional_single_game.json --output artifacts/experiments/v1_demo_eval_20260327T175315Z/functional_single_game.md
```

## MVP Features

- Room creation, joining, and ready state
- Avalon state machine from lobby to game over
- Human and AI players in the same room
- Public, player, spectator, and god views
- Event log persistence and replay endpoint
- Streamlit pages for lobby, stage, private player view, god view, and agent console

See [architecture overview](/home/chenhan/openAvalon/docs/architecture/overview.md) and [API notes](/home/chenhan/openAvalon/docs/api/endpoints.md) for details.
