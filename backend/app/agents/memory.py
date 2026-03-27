from __future__ import annotations

from collections import defaultdict


def build_initial_memory(player_ids: list[str], self_id: str) -> dict:
    suspicion = {player_id: 0.0 for player_id in player_ids if player_id != self_id}
    return {"suspicion": suspicion, "notes": []}


def update_memory_with_votes(memory: dict, vote_history: list[dict], self_id: str) -> dict:
    suspicion = defaultdict(float, memory.get("suspicion", {}))
    for vote in vote_history[-5:]:
        if vote["player_id"] == self_id:
            continue
        suspicion[vote["player_id"]] += 0.1 if vote["vote_value"] == "reject" else -0.02
    memory["suspicion"] = dict(suspicion)
    return memory

