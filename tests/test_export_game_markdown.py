from __future__ import annotations

from scripts.export_game_markdown import render_markdown


def test_render_markdown_groups_rounds_and_formats_events():
    markdown = render_markdown(
        game_id="game_1",
        room_id="room_1",
        winner="good",
        player_rows=[
            {"player_id": "p1", "seat_index": 0, "player_type": "agent"},
            {"player_id": "p2", "seat_index": 1, "player_type": "agent"},
        ],
        roles={"p1": "Merlin", "p2": "Assassin"},
        events=[
            {
                "type": "game_started",
                "room_id": "room_1",
                "game_id": "game_1",
                "seq": 1,
                "timestamp": 0,
                "visibility": "public",
                "payload": {"room_id": "room_1"},
                "round_number": 1,
                "phase": "ROLE_REVEAL",
            },
            {
                "type": "team_proposed",
                "room_id": "room_1",
                "game_id": "game_1",
                "seq": 2,
                "timestamp": 1,
                "visibility": "public",
                "payload": {"player_id": "p1", "team": ["p1", "p2"]},
                "round_number": 1,
                "phase": "DISCUSSION",
            },
            {
                "type": "agent_thinking_summary",
                "room_id": "room_1",
                "game_id": "game_1",
                "seq": 3,
                "timestamp": 2,
                "visibility": "god",
                "payload": {"player_id": "p2", "summary": "suspicious"},
                "round_number": 1,
                "phase": "DISCUSSION",
            },
            {
                "type": "game_over",
                "room_id": "room_1",
                "game_id": "game_1",
                "seq": 4,
                "timestamp": 3,
                "visibility": "public",
                "payload": {"winner": "good"},
                "round_number": 1,
                "phase": "GAME_OVER",
            },
        ],
        include_god_events=True,
    )

    assert "# 游戏日志 `game_1`" in markdown
    assert "## Round 1" in markdown
    assert "### Discussion" in markdown
    assert "`p1` 提名队伍" in markdown
    assert "[思考] `p2`" in markdown
    assert "游戏结束，胜方: `good`" in markdown
