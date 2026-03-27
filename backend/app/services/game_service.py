from __future__ import annotations

import random
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntimeService
from app.core.enums import Alignment, GamePhase, GameStatus, PlayerType, RoomStatus
from app.core.perf import perf_recorder
from app.core.time_utils import utc_now
from app.db.tables import AssassinationActionTable, GameRoleTable, GameTable, ProposalTable, QuestActionTable, RoomPlayerTable, RoomTable, VoteTable
from app.game.round_manager import next_leader_seat, required_team_size
from app.game.roles import get_role_set
from app.game.validators import require, require_phase
from app.services.event_service import EventService
from app.services.visibility_service import VisibilityService


class GameService:
    def __init__(self, visibility_service: VisibilityService, event_service: EventService):
        self.visibility_service = visibility_service
        self.event_service = event_service
        self.agent_runtime = AgentRuntimeService(visibility_service)

    def start_game(self, db: Session, room_id: str, requested_by: str) -> GameTable:
        room = db.query(RoomTable).filter(RoomTable.id == room_id).one_or_none()
        if not room:
            raise HTTPException(status_code=404, detail="Room not found")
        require(room.host_id == requested_by, "Only the host can start the game")
        players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == room_id).order_by(RoomPlayerTable.seat_index.asc()).all()
        require(len(players) == room.config_json["player_count"], "Room is not full")
        require(all(player.ready or player.player_id == room.host_id for player in players), "All players must be ready")
        active = db.query(GameTable).filter(GameTable.room_id == room_id, GameTable.status == GameStatus.ACTIVE.value).one_or_none()
        require(active is None, "An active game already exists")

        game = GameTable(
            id=f"game_{uuid4().hex[:8]}",
            room_id=room_id,
            status=GameStatus.ACTIVE.value,
            round_number=1,
            current_leader_seat=0,
            current_phase=GamePhase.ROLE_REVEAL.value,
            metadata_json={},
        )
        db.add(game)
        db.flush()

        role_set = get_role_set(len(players))
        random_seed = room.config_json.get("random_seed")
        if random_seed is not None:
            random.Random(random_seed).shuffle(role_set)
        for player, (role_name, alignment) in zip(players, role_set):
            db.add(GameRoleTable(game_id=game.id, player_id=player.player_id, role_name=role_name, alignment=alignment))
        room.status = RoomStatus.IN_GAME.value
        db.flush()

        self.event_service.emit(db, game, "game_started", {"room_id": room_id})
        self.event_service.emit(db, game, "phase_changed", {"phase": GamePhase.ROLE_REVEAL.value})
        self._enter_round_start(db, game)
        self._advance_agents(db, game)
        return game

    def get_game(self, db: Session, game_id: str) -> GameTable:
        game = db.query(GameTable).filter(GameTable.id == game_id).one_or_none()
        if not game:
            raise HTTPException(status_code=404, detail="Game not found")
        return game

    def submit_team_proposal(self, db: Session, game_id: str, player_id: str, team: list[str], auto_advance: bool = True) -> GameTable:
        game = self.get_game(db, game_id)
        require_phase(game.current_phase, GamePhase.LEADER_PROPOSAL)
        players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).all()
        leader = next(player for player in players if player.seat_index == game.current_leader_seat)
        require(leader.player_id == player_id, "Only the current leader can propose")
        require(len(team) == required_team_size(len(players), game.round_number), "Incorrect team size")
        require(all(member in {player.player_id for player in players} for member in team), "Unknown player in proposal")

        db.add(ProposalTable(game_id=game.id, round_number=game.round_number, leader_player_id=player_id, proposed_team_json=team))
        game.current_phase = GamePhase.DISCUSSION.value
        db.flush()
        self.event_service.emit(db, game, "team_proposed", {"player_id": player_id, "team": team})
        self.event_service.emit(db, game, "phase_changed", {"phase": GamePhase.DISCUSSION.value})
        if auto_advance:
            self._advance_agents(db, game)
        return game

    def submit_speech(self, db: Session, game_id: str, player_id: str, speech: str, auto_advance: bool = True) -> GameTable:
        game = self.get_game(db, game_id)
        require_phase(game.current_phase, GamePhase.DISCUSSION)
        players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).order_by(RoomPlayerTable.seat_index.asc()).all()
        current_speaker = players[game.discussion_turn_index]
        require(current_speaker.player_id == player_id, "It is not this player's turn to speak")
        self.event_service.emit(db, game, "speech_committed", {"player_id": player_id, "speech": speech})
        game.discussion_turn_index += 1
        if game.discussion_turn_index >= len(players):
            game.discussion_turn_index = 0
            game.current_phase = GamePhase.VOTE.value
            self.event_service.emit(db, game, "phase_changed", {"phase": GamePhase.VOTE.value})
        db.flush()
        if auto_advance:
            self._advance_agents(db, game)
        return game

    def submit_vote(self, db: Session, game_id: str, player_id: str, vote: str, auto_advance: bool = True) -> GameTable:
        game = self.get_game(db, game_id)
        require_phase(game.current_phase, GamePhase.VOTE)
        require(vote in {"approve", "reject"}, "Vote must be approve or reject")
        if (
            db.query(VoteTable)
            .filter(VoteTable.game_id == game_id, VoteTable.round_number == game.round_number, VoteTable.player_id == player_id)
            .first()
        ):
            raise HTTPException(status_code=400, detail="Vote already submitted")
        db.add(VoteTable(game_id=game.id, round_number=game.round_number, player_id=player_id, vote_value=vote))
        db.flush()

        player_count = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).count()
        vote_count = db.query(VoteTable).filter(VoteTable.game_id == game.id, VoteTable.round_number == game.round_number).count()
        if vote_count >= player_count:
            self._resolve_votes(db, game)
        if auto_advance:
            self._advance_agents(db, game)
        return game

    def submit_quest_action(self, db: Session, game_id: str, player_id: str, action: str, auto_advance: bool = True) -> GameTable:
        game = self.get_game(db, game_id)
        require_phase(game.current_phase, GamePhase.QUEST_EXECUTION)
        require(action in {"success", "fail"}, "Quest action must be success or fail")
        latest = (
            db.query(ProposalTable)
            .filter(ProposalTable.game_id == game.id, ProposalTable.round_number == game.round_number)
            .order_by(ProposalTable.id.desc())
            .first()
        )
        require(latest is not None and player_id in latest.proposed_team_json, "Only selected players can act on the quest")
        alignment = (
            db.query(GameRoleTable)
            .filter(GameRoleTable.game_id == game.id, GameRoleTable.player_id == player_id)
            .one()
            .alignment
        )
        if alignment == Alignment.GOOD.value and action == "fail":
            raise HTTPException(status_code=400, detail="Good players cannot fail quests")
        if (
            db.query(QuestActionTable)
            .filter(QuestActionTable.game_id == game.id, QuestActionTable.round_number == game.round_number, QuestActionTable.player_id == player_id)
            .first()
        ):
            raise HTTPException(status_code=400, detail="Quest action already submitted")
        db.add(QuestActionTable(game_id=game.id, round_number=game.round_number, player_id=player_id, action_value=action))
        db.flush()

        quest_count = (
            db.query(QuestActionTable)
            .filter(QuestActionTable.game_id == game.id, QuestActionTable.round_number == game.round_number)
            .count()
        )
        if latest and quest_count >= len(latest.proposed_team_json):
            self._resolve_quest(db, game)
        if auto_advance:
            self._advance_agents(db, game)
        return game

    def submit_assassination(self, db: Session, game_id: str, player_id: str, target_player_id: str, auto_advance: bool = True) -> GameTable:
        game = self.get_game(db, game_id)
        require_phase(game.current_phase, GamePhase.ASSASSINATION)
        role = db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id, GameRoleTable.player_id == player_id).one().role_name
        require(role == "Assassin", "Only Assassin can choose the target")
        db.add(AssassinationActionTable(game_id=game.id, assassin_player_id=player_id, target_player_id=target_player_id))
        target_role = (
            db.query(GameRoleTable)
            .filter(GameRoleTable.game_id == game.id, GameRoleTable.player_id == target_player_id)
            .one()
            .role_name
        )
        game.current_phase = GamePhase.GAME_OVER.value
        game.status = GameStatus.FINISHED.value
        game.ended_at = utc_now()
        game.winner = Alignment.EVIL.value if target_role == "Merlin" else Alignment.GOOD.value
        db.flush()
        self.event_service.emit(db, game, "assassination_revealed", {"assassin": player_id, "target": target_player_id})
        self.event_service.emit(db, game, "game_over", {"winner": game.winner})
        self.event_service.emit(
            db,
            game,
            "roles_revealed",
            {"roles": {row.player_id: row.role_name for row in db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id).all()}},
            visibility="god",
        )
        return game

    def _enter_round_start(self, db: Session, game: GameTable) -> None:
        game.current_phase = GamePhase.ROUND_START.value
        db.flush()
        self.event_service.emit(db, game, "round_started", {"round_number": game.round_number})
        self.event_service.emit(db, game, "leader_changed", {"seat_index": game.current_leader_seat})
        game.current_phase = GamePhase.LEADER_PROPOSAL.value
        db.flush()
        self.event_service.emit(db, game, "phase_changed", {"phase": GamePhase.LEADER_PROPOSAL.value})

    def _resolve_votes(self, db: Session, game: GameTable) -> None:
        votes = db.query(VoteTable).filter(VoteTable.game_id == game.id, VoteTable.round_number == game.round_number).all()
        approve = sum(1 for vote in votes if vote.vote_value == "approve")
        reject = len(votes) - approve
        approved = approve > reject
        game.current_phase = GamePhase.VOTE_RESULT.value
        db.flush()
        self.event_service.emit(
            db,
            game,
            "vote_revealed",
            {"approved": approved, "approve_count": approve, "reject_count": reject, "votes": {vote.player_id: vote.vote_value for vote in votes}},
        )
        if approved:
            game.rejection_streak = 0
            game.current_phase = GamePhase.QUEST_EXECUTION.value
            db.flush()
            self.event_service.emit(db, game, "phase_changed", {"phase": GamePhase.QUEST_EXECUTION.value})
        else:
            players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).all()
            game.rejection_streak += 1
            game.current_leader_seat = next_leader_seat(game.current_leader_seat, len(players))
            game.round_number += 1
            db.flush()
            self._enter_round_start(db, game)

    def _resolve_quest(self, db: Session, game: GameTable) -> None:
        actions = db.query(QuestActionTable).filter(QuestActionTable.game_id == game.id, QuestActionTable.round_number == game.round_number).all()
        fails = sum(1 for action in actions if action.action_value == "fail")
        success = fails == 0
        if success:
            game.quest_success_count += 1
        else:
            game.quest_fail_count += 1
        game.current_phase = GamePhase.QUEST_RESULT.value
        db.flush()
        self.event_service.emit(
            db,
            game,
            "quest_result_revealed",
            {"round_number": game.round_number, "success": success, "fail_count": fails},
        )
        if game.quest_fail_count >= 3:
            game.current_phase = GamePhase.GAME_OVER.value
            game.status = GameStatus.FINISHED.value
            game.ended_at = utc_now()
            game.winner = Alignment.EVIL.value
            db.flush()
            self.event_service.emit(db, game, "game_over", {"winner": game.winner})
            return
        if game.quest_success_count >= 3:
            game.current_phase = GamePhase.ASSASSINATION.value
            db.flush()
            self.event_service.emit(db, game, "phase_changed", {"phase": GamePhase.ASSASSINATION.value})
            return
        players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).all()
        game.round_number += 1
        game.current_leader_seat = next_leader_seat(game.current_leader_seat, len(players))
        db.flush()
        self._enter_round_start(db, game)

    def _advance_agents(self, db: Session, game: GameTable) -> None:
        with perf_recorder.measure("game.advance_agents"):
            while game.status == GameStatus.ACTIVE.value:
                room_players = db.query(RoomPlayerTable).filter(RoomPlayerTable.room_id == game.room_id).order_by(RoomPlayerTable.seat_index.asc()).all()
                roles = {row.player_id: row.role_name for row in db.query(GameRoleTable).filter(GameRoleTable.game_id == game.id).all()}
                latest_proposal = (
                    db.query(ProposalTable)
                    .filter(ProposalTable.game_id == game.id, ProposalTable.round_number == game.round_number)
                    .order_by(ProposalTable.id.desc())
                    .first()
                )
                proposal_team = latest_proposal.proposed_team_json if latest_proposal else []

                if game.current_phase == GamePhase.LEADER_PROPOSAL.value:
                    leader = next(player for player in room_players if player.seat_index == game.current_leader_seat)
                    if leader.player_type != PlayerType.AGENT.value:
                        return
                    decision = self.agent_runtime.decide(db, game.id, leader.player_id)
                    team_size = required_team_size(len(room_players), game.round_number)
                    if len(decision["action"]["value"]) != team_size:
                        decision["action"]["value"] = [player.player_id for player in room_players[:team_size]]
                    self.event_service.emit(db, game, "agent_thinking_summary", {"player_id": leader.player_id, "summary": decision["reasoning_summary"]}, visibility="god")
                    self.submit_team_proposal(db, game.id, leader.player_id, decision["action"]["value"], auto_advance=False)
                    continue

                if game.current_phase == GamePhase.DISCUSSION.value:
                    next_speaker = room_players[game.discussion_turn_index]
                    if next_speaker.player_type != PlayerType.AGENT.value:
                        return
                    decision = self.agent_runtime.decide(db, game.id, next_speaker.player_id)
                    self.event_service.emit(db, game, "agent_thinking_summary", {"player_id": next_speaker.player_id, "summary": decision["reasoning_summary"]}, visibility="god")
                    self.submit_speech(db, game.id, next_speaker.player_id, decision["speech"], auto_advance=False)
                    continue

                if game.current_phase == GamePhase.VOTE.value:
                    pending = [
                        player
                        for player in room_players
                        if not db.query(VoteTable)
                        .filter(VoteTable.game_id == game.id, VoteTable.round_number == game.round_number, VoteTable.player_id == player.player_id)
                        .first()
                    ]
                    if not pending:
                        return
                    next_voter = pending[0]
                    if next_voter.player_type != PlayerType.AGENT.value:
                        return
                    decision = self.agent_runtime.decide(db, game.id, next_voter.player_id)
                    self.event_service.emit(db, game, "agent_thinking_summary", {"player_id": next_voter.player_id, "summary": decision["reasoning_summary"]}, visibility="god")
                    self.submit_vote(db, game.id, next_voter.player_id, decision["action"]["value"], auto_advance=False)
                    continue

                if game.current_phase == GamePhase.QUEST_EXECUTION.value:
                    pending = [
                        player_id
                        for player_id in proposal_team
                        if not db.query(QuestActionTable)
                        .filter(QuestActionTable.game_id == game.id, QuestActionTable.round_number == game.round_number, QuestActionTable.player_id == player_id)
                        .first()
                    ]
                    if not pending:
                        return
                    actor = next(player for player in room_players if player.player_id == pending[0])
                    if actor.player_type != PlayerType.AGENT.value:
                        return
                    decision = self.agent_runtime.decide(db, game.id, actor.player_id)
                    self.event_service.emit(db, game, "agent_thinking_summary", {"player_id": actor.player_id, "summary": decision["reasoning_summary"]}, visibility="god")
                    self.submit_quest_action(db, game.id, actor.player_id, decision["action"]["value"], auto_advance=False)
                    continue

                if game.current_phase == GamePhase.ASSASSINATION.value:
                    assassin = next((player for player in room_players if roles.get(player.player_id) == "Assassin"), None)
                    if not assassin or assassin.player_type != PlayerType.AGENT.value:
                        return
                    decision = self.agent_runtime.decide(db, game.id, assassin.player_id)
                    self.event_service.emit(db, game, "agent_thinking_summary", {"player_id": assassin.player_id, "summary": decision["reasoning_summary"]}, visibility="god")
                    self.submit_assassination(db, game.id, assassin.player_id, decision["action"]["value"], auto_advance=False)
                    continue
                return
