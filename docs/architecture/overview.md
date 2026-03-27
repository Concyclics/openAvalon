# Architecture Overview

`openAvalon` is organized as a realtime event-driven Avalon prototype.

## Layers

1. Presentation: Streamlit multipage UI for lobby, stage, private view, god view, and agent console.
2. Realtime gateway: FastAPI WebSocket room channel for room-scoped event delivery.
3. Game orchestrator: state machine, rule validation, round manager, and quest resolution.
4. Agent runtime: heuristic agent inputs, memory snapshots, and structured actions.
5. Persistence: SQLite tables for rooms, players, games, roles, events, votes, quests, and memory snapshots.
6. Media: reserved for future TTS/STT integration.

## MVP Limits

- Supports 5 or 6 player games.
- Uses heuristic agents rather than live LLM calls.
- Streamlit polls REST endpoints; WebSocket is available for future richer clients.

