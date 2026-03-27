# API Endpoints

## Rooms

- `POST /api/rooms`
- `POST /api/rooms/{room_id}/join`
- `POST /api/rooms/{room_id}/ready`
- `POST /api/rooms/{room_id}/start`
- `GET /api/rooms/{room_id}`

## Games

- `GET /api/games/{game_id}`
- `GET /api/games/{game_id}/player/{player_id}`
- `GET /api/games/{game_id}/god`
- `POST /api/games/{game_id}/proposal`
- `POST /api/games/{game_id}/speech`
- `POST /api/games/{game_id}/vote`
- `POST /api/games/{game_id}/quest`
- `POST /api/games/{game_id}/assassination`
- `GET /api/games/{game_id}/replay`

## Agents

- `GET /api/agents`
- `POST /api/agents`
- `GET /api/agents/provider`
- `GET /api/agents/{agent_id}/logs?game_id=...`

## Experiments

- `POST /api/experiments/runs`
- `GET /api/experiments/{run_id}`

## WebSocket

- `GET /ws/rooms/{room_id}?viewer_id=...&view=player|spectator|god`
