from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, UTC
from pathlib import Path
from typing import Any

from app.db import session as session_module
from app.db.tables import GameEventTable, GameRoleTable, GameTable, RoomPlayerTable


PHASE_LABELS = {
    "ROLE_REVEAL": "Role Reveal",
    "ROUND_START": "Round Start",
    "LEADER_PROPOSAL": "Leader Proposal",
    "DISCUSSION": "Discussion",
    "VOTE": "Vote",
    "VOTE_RESULT": "Vote Result",
    "QUEST_EXECUTION": "Quest Execution",
    "QUEST_RESULT": "Quest Result",
    "ASSASSINATION": "Assassination",
    "GAME_OVER": "Game Over",
}


def infer_inputs(single_game_report: Path) -> tuple[Path, str]:
    payload = json.loads(single_game_report.read_text(encoding="utf-8"))
    game_id = payload["verification"]["game_id"]
    db_path = single_game_report.with_name("functional_single_game.db")
    return db_path, game_id


def format_timestamp(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def format_event(event: dict[str, Any], seat_map: dict[str, int], roles: dict[str, str], include_god_events: bool) -> str | None:
    event_type = event["type"]
    payload = event["payload"]

    if event_type == "agent_thinking_summary":
        if not include_god_events:
            return None
        player_id = payload.get("player_id", "unknown")
        return f"- [思考] `{player_id}`: {payload.get('summary', '')}"
    if event_type == "team_proposed":
        team = ", ".join(f"`{member}`" for member in payload.get("team", []))
        return f"- `{payload.get('player_id', 'unknown')}` 提名队伍: {team}"
    if event_type == "speech_committed":
        return f"- `{payload.get('player_id', 'unknown')}` 发言: {payload.get('speech', '')}"
    if event_type == "vote_revealed":
        votes = payload.get("votes", {})
        vote_text = ", ".join(f"`{player}`={value}" for player, value in votes.items())
        verdict = "approved" if payload.get("approved") else "rejected"
        return (
            f"- 投票结果: `{verdict}`"
            f" approve={payload.get('approve_count', 0)} reject={payload.get('reject_count', 0)}"
            f" | 明细: {vote_text}"
        )
    if event_type == "quest_result_revealed":
        result = "success" if payload.get("success") else "fail"
        return f"- 任务结果: `{result}` fail_count={payload.get('fail_count', 0)}"
    if event_type == "assassination_revealed":
        return f"- 刺杀: `{payload.get('assassin', 'unknown')}` -> `{payload.get('target', 'unknown')}`"
    if event_type == "game_over":
        return f"- 游戏结束，胜方: `{payload.get('winner', 'unknown')}`"
    if event_type == "roles_revealed":
        role_text = ", ".join(f"`{player}`={role}" for player, role in payload.get("roles", {}).items())
        return f"- 身份揭示: {role_text}"
    if event_type == "leader_changed":
        seat_index = payload.get("seat_index")
        leader = next((player for player, seat in seat_map.items() if seat == seat_index), f"seat_{seat_index}")
        return f"- 队长切换: `{leader}` (seat {seat_index})"
    if event_type == "round_started":
        return f"- 回合开始: round `{payload.get('round_number')}`"
    if event_type == "phase_changed":
        return None
    if event_type == "game_started":
        return f"- 游戏开始，房间 `{payload.get('room_id', '')}`"
    return f"- `{event_type}`: `{json.dumps(payload, ensure_ascii=False)}`"


def render_markdown(
    *,
    game_id: str,
    room_id: str,
    winner: str | None,
    player_rows: list[dict[str, Any]],
    roles: dict[str, str],
    events: list[dict[str, Any]],
    include_god_events: bool = True,
) -> str:
    seat_map = {row["player_id"]: row["seat_index"] for row in player_rows}
    rounds: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        rounds[event["round_number"]].append(event)

    lines = [
        f"# 游戏日志 `{game_id}`",
        "",
        "## 概览",
        "",
        f"- Room: `{room_id}`",
        f"- Winner: `{winner or 'unknown'}`",
        f"- Event count: `{len(events)}`",
        f"- Include god events: `{include_god_events}`",
        "",
        "## 玩家",
        "",
    ]
    for row in sorted(player_rows, key=lambda item: item["seat_index"]):
        role = roles.get(row["player_id"], "unknown")
        lines.append(
            f"- Seat `{row['seat_index']}` `{row['player_id']}` ({row['player_type']}): `{role}`"
        )

    for round_number in sorted(rounds):
        round_events = rounds[round_number]
        lines.extend(["", f"## Round {round_number}", ""])
        current_phase = None
        for event in round_events:
            phase = event["phase"]
            if phase != current_phase:
                current_phase = phase
                lines.extend([f"### {PHASE_LABELS.get(phase, phase)}", ""])
            rendered = format_event(event, seat_map, roles, include_god_events)
            if rendered:
                lines.append(rendered)

    if events:
        lines.extend(
            [
                "",
                "## 时间",
                "",
                f"- First event: `{format_timestamp(events[0]['timestamp'])}`",
                f"- Last event: `{format_timestamp(events[-1]['timestamp'])}`",
            ]
        )
    return "\n".join(lines) + "\n"


def load_markdown(db_path: Path, game_id: str, include_god_events: bool) -> str:
    session_module.reconfigure_engine(f"sqlite:///{db_path}")
    db = session_module.SessionLocal()
    try:
        game = db.query(GameTable).filter(GameTable.id == game_id).one()
        player_rows = [
            {
                "player_id": row.player_id,
                "seat_index": row.seat_index,
                "player_type": row.player_type,
            }
            for row in db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).all()
        ]
        roles = {row.player_id: row.role_name for row in db.query(GameRoleTable).filter(GameRoleTable.game_id == game_id).all()}
        events = [
            {
                "type": row.event_type,
                "room_id": row.room_id,
                "game_id": row.game_id,
                "seq": row.seq,
                "timestamp": int(row.created_at.timestamp()),
                "visibility": row.visible_to,
                "payload": row.payload_json,
                "round_number": row.round_number,
                "phase": row.phase,
            }
            for row in db.query(GameEventTable).filter(GameEventTable.game_id == game_id).order_by(GameEventTable.seq.asc()).all()
        ]
        return render_markdown(
            game_id=game.id,
            room_id=game.room_id,
            winner=game.winner,
            player_rows=player_rows,
            roles=roles,
            events=events,
            include_god_events=include_god_events,
        )
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Export one game's round-by-round logs to Markdown.")
    parser.add_argument("--db-path", default="")
    parser.add_argument("--game-id", default="")
    parser.add_argument("--single-game-report", default="")
    parser.add_argument("--output", default="")
    parser.add_argument("--public-only", action="store_true")
    args = parser.parse_args()

    if args.single_game_report:
        db_path, game_id = infer_inputs(Path(args.single_game_report))
    else:
        if not args.db_path or not args.game_id:
            raise SystemExit("Provide either --single-game-report or both --db-path and --game-id.")
        db_path = Path(args.db_path)
        game_id = args.game_id

    markdown = load_markdown(db_path, game_id, include_god_events=not args.public_only)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
