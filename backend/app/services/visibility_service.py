from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.enums import Alignment, GameStatus, PlayerType, RoomStatus
from app.core.perf import perf_recorder
from app.db.tables import AgentInvocationTable, GameEventTable, GameRoleTable, GameTable, MemorySnapshotTable, ProposalTable, QuestActionTable, RoomPlayerTable, RoomTable, VoteTable
from app.game.round_manager import required_team_size
from app.game.visibility import role_hints_for_player
from app.schemas.game import GameStageViewModel, GodViewModel, PlayerCardView, PlayerPrivateViewModel
from app.schemas.room import RoomViewModel, SeatView


class VisibilityService:
    def build_room_view(self, db: Session, room_id: str) -> RoomViewModel:
        room = db.query(RoomTable).filter(RoomTable.id == room_id).one()
        seats = [
            SeatView(
                player_id=player.player_id,
                display_name=player.display_name,
                seat_index=player.seat_index,
                player_type=player.player_type,
                ready=player.ready,
            )
            for player in sorted(room.players, key=lambda item: item.seat_index)
        ]
        available_actions = ["join", "ready"]
        if room.status == RoomStatus.LOBBY.value:
            available_actions.append("start")
        return RoomViewModel(
            id=room.id,
            name=room.name,
            host_id=room.host_id,
            status=room.status,
            config=room.config_json,
            seats=seats,
            available_actions=available_actions,
        )

    def _build_game_stage(self, db: Session, game: GameTable, viewer_id: str | None = None, include_roles: bool = False) -> GameStageViewModel:
        with perf_recorder.measure("visibility.build_game_stage"):
            room_players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).order_by(RoomPlayerTable.seat_index.asc()).all()
            latest_proposal = (
                db.query(ProposalTable)
                .filter(ProposalTable.game_id == game.id, ProposalTable.round_number == game.round_number)
                .order_by(ProposalTable.id.desc())
                .first()
            )
            votes = db.query(VoteTable).filter(VoteTable.game_id == game.id).order_by(VoteTable.id.asc()).all()
            events = db.query(GameEventTable).filter(GameEventTable.game_id == game.id).order_by(GameEventTable.seq.asc()).all()
            roles = {row.player_id: row.role_name for row in db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id).all()}

            current_round_votes = {vote.player_id: vote.vote_value for vote in votes if vote.round_number == game.round_number}
            proposal_team = latest_proposal.proposed_team_json if latest_proposal else []
            leader = next((player.player_id for player in room_players if player.seat_index == game.current_leader_seat), None)
            players = [
                PlayerCardView(
                    player_id=player.player_id,
                    display_name=player.display_name,
                    seat_index=player.seat_index,
                    player_type=player.player_type,
                    is_leader=player.seat_index == game.current_leader_seat,
                    on_team=player.player_id in proposal_team,
                    vote=current_round_votes.get(player.player_id),
                    ready=player.ready,
                    role_hint=roles.get(player.player_id) if include_roles else None,
                )
                for player in room_players
            ]
            allowed_actions = []
            if viewer_id:
                viewer = next((player for player in room_players if player.player_id == viewer_id), None)
                if viewer:
                    if game.current_phase == "LEADER_PROPOSAL" and viewer.seat_index == game.current_leader_seat:
                        allowed_actions.append("propose_team")
                    if game.current_phase == "DISCUSSION" and room_players[game.discussion_turn_index].player_id == viewer.player_id:
                        allowed_actions.append("speak")
                    if game.current_phase == "VOTE":
                        allowed_actions.append("vote")
                    if game.current_phase == "QUEST_EXECUTION" and viewer.player_id in proposal_team:
                        allowed_actions.append("quest_action")
                    if game.current_phase == "ASSASSINATION" and roles.get(viewer.player_id) == "Assassin":
                        allowed_actions.append("assassinate")

            transcript = [
                {
                    "seq": event.seq,
                    "player_id": event.payload_json.get("player_id"),
                    "speech": event.payload_json.get("speech"),
                }
                for event in events
                if event.event_type == "speech_committed"
            ]
            proposal_history = [
                {"round_number": proposal.round_number, "leader_player_id": proposal.leader_player_id, "team": proposal.proposed_team_json}
                for proposal in db.query(ProposalTable).filter(ProposalTable.game_id == game.id).order_by(ProposalTable.id.asc()).all()
            ]
            vote_history = [
                {"round_number": vote.round_number, "player_id": vote.player_id, "vote_value": vote.vote_value}
                for vote in votes
            ]
            quest_history = [
                event.payload_json for event in events if event.event_type == "quest_result_revealed"
            ]
            return GameStageViewModel(
                game_id=game.id,
                room_id=game.room_id,
                status=game.status,
                phase=game.current_phase,
                round_number=game.round_number,
                leader_player_id=leader,
                required_team_size=required_team_size(len(room_players), game.round_number),
                quest_score={"success": game.quest_success_count, "fail": game.quest_fail_count},
                proposal_team=proposal_team,
                transcript=transcript,
                proposal_history=proposal_history,
                vote_history=vote_history,
                quest_history=quest_history,
                players=players,
                allowed_actions=allowed_actions,
                winner=game.winner,
            )

    def build_public_view(self, db: Session, game_id: str) -> GameStageViewModel:
        game = db.query(GameTable).filter(GameTable.id == game_id).one()
        return self._build_game_stage(db, game)

    def build_player_view(self, db: Session, game_id: str, player_id: str) -> PlayerPrivateViewModel:
        game = db.query(GameTable).filter(GameTable.id == game_id).one()
        stage = self._build_game_stage(db, game, viewer_id=player_id)
        roles = {row.player_id: row.role_name for row in db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id).all()}
        alignments = {row.player_id: row.alignment for row in db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id).all()}
        latest_memory = (
            db.query(MemorySnapshotTable)
            .filter(MemorySnapshotTable.game_id == game_id, MemorySnapshotTable.player_id == player_id)
            .order_by(MemorySnapshotTable.id.desc())
            .first()
        )
        role = roles.get(player_id)
        return PlayerPrivateViewModel(
            game=stage,
            role=role,
            alignment=alignments.get(player_id),
            private_hints=role_hints_for_player(role, roles, alignments, player_id) if role else [],
            latest_memory=latest_memory.snapshot_json if latest_memory else {},
        )

    def build_agent_view(self, db: Session, game_id: str, player_id: str) -> PlayerPrivateViewModel:
        return self.build_player_view(db, game_id, player_id)

    def build_spectator_view(self, db: Session, game_id: str) -> GameStageViewModel:
        return self.build_public_view(db, game_id)

    def build_god_view(self, db: Session, game_id: str) -> GodViewModel:
        game = db.query(GameTable).filter(GameTable.id == game_id).one()
        stage = self._build_game_stage(db, game, include_roles=True)
        role_rows = db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id).all()
        roles = {row.player_id: row.role_name for row in role_rows}
        alignments = {row.player_id: row.alignment for row in role_rows}
        memory_rows = db.query(MemorySnapshotTable).filter(MemorySnapshotTable.game_id == game.id).order_by(MemorySnapshotTable.id.asc()).all()
        latest_by_player = {}
        for memory in memory_rows:
            latest_by_player[memory.player_id] = memory.snapshot_json

        suspicion_matrix = []
        for player_id, snapshot in latest_by_player.items():
            for target, score in snapshot.get("belief_update", {}).items():
                suspicion_matrix.append({"source": player_id, "target": target, "score": score})

        timeline = [
            {"seq": event.seq, "type": event.event_type, "round_number": event.round_number, "phase": event.phase}
            for event in db.query(GameEventTable).filter(GameEventTable.game_id == game.id).order_by(GameEventTable.seq.asc()).all()
        ]
        latest_invocations = [
            {
                "player_id": row.player_id,
                "phase": row.phase,
                "duration_ms": row.duration_ms,
                "fallback_used": row.fallback_used,
                "reasoning_trace": row.reasoning_trace[:400],
                "error_text": row.error_text,
                "total_tokens": row.total_tokens,
                "tool_name": (row.parsed_output_json or {}).get("tool_name"),
                "tool_arguments": (row.parsed_output_json or {}).get("tool_arguments") or {},
            }
            for row in db.query(AgentInvocationTable)
            .filter(AgentInvocationTable.game_id == game.id)
            .order_by(AgentInvocationTable.id.desc())
            .limit(8)
            .all()
        ]
        return GodViewModel(
            game=stage,
            roles=roles,
            alignments=alignments,
            suspicion_matrix=suspicion_matrix,
            agent_summaries=[{"player_id": player_id, **snapshot} for player_id, snapshot in latest_by_player.items()],
            timeline=timeline,
            latest_invocations=latest_invocations,
        )
