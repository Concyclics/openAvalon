from __future__ import annotations

from app.core.enums import Alignment, RoleName


def role_hints_for_player(role_name: str, all_roles: dict[str, str], all_alignments: dict[str, str], self_id: str) -> list[str]:
    if role_name == RoleName.MERLIN.value:
        return [player_id for player_id, alignment in all_alignments.items() if alignment == Alignment.EVIL.value]
    if role_name == RoleName.PERCIVAL.value:
        return [player_id for player_id, role in all_roles.items() if role == RoleName.MERLIN.value]
    if all_alignments.get(self_id) == Alignment.EVIL.value:
        return [player_id for player_id, alignment in all_alignments.items() if alignment == Alignment.EVIL.value and player_id != self_id]
    return []

