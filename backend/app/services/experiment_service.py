from __future__ import annotations

import json
import random
from pathlib import Path
from statistics import mean
from time import perf_counter
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.perf import perf_recorder
from app.core.time_utils import utc_now
from app.db.tables import AgentInvocationTable, ExperimentGameSummaryTable, ExperimentRunTable, GameEventTable, RoomPlayerTable
from app.schemas.experiment import ExperimentRunRequest
from app.services.event_service import EventService
from app.services.game_service import GameService
from app.services.room_service import RoomService
from app.services.visibility_service import VisibilityService
from app.schemas.room import JoinRoomRequest, ReadyRequest, RoomCreateRequest


class ExperimentService:
    def __init__(self) -> None:
        visibility_service = VisibilityService()
        self.room_service = RoomService()
        self.game_service = GameService(visibility_service, EventService())

    def create_run(self, db: Session, payload: ExperimentRunRequest) -> ExperimentRunTable:
        seeds = list(range(payload.seed_start, payload.seed_start + payload.seed_count))
        run = ExperimentRunTable(
            id=f"run_{uuid4().hex[:8]}",
            model_name=settings.llm_model,
            llm_base_url=settings.llm_base_url,
            requested_games=payload.requested_games,
            player_count=payload.player_count,
            seeds_json=seeds,
            status="running",
            summary_json={},
        )
        db.add(run)
        db.flush()
        self._execute_run(db, run, payload)
        db.flush()
        return run

    def _execute_run(self, db: Session, run: ExperimentRunTable, payload: ExperimentRunRequest) -> None:
        output_dir = Path(settings.experiment_output_dir) / run.id
        output_dir.mkdir(parents=True, exist_ok=True)
        summaries = []
        for index in range(payload.requested_games):
            seed = run.seeds_json[index % len(run.seeds_json)]
            summaries.append(self._play_one_game(db, run.id, payload.player_count, seed, index))
            db.commit()

        summary_json = self._build_summary(db, run.id, summaries)
        run.summary_json = summary_json
        run.status = "completed"
        run.ended_at = utc_now()
        (output_dir / "summary.json").write_text(json.dumps(summary_json, indent=2), encoding="utf-8")

    def _play_one_game(self, db: Session, run_id: str, player_count: int, seed: int, game_index: int) -> dict:
        perf_recorder.reset()
        random.seed(seed * 1000 + game_index)
        started = perf_counter()
        host_id = f"exp_host_{game_index}"
        room = self.room_service.create_room(
            db,
            RoomCreateRequest(name=f"Experiment {game_index}", host_id=host_id, config={"player_count": player_count}),
        )
        host_row = (
            db.query(RoomPlayerTable)
            .filter(RoomPlayerTable.room_id == room.id, RoomPlayerTable.player_id == host_id)
            .one()
        )
        host_row.player_type = "agent"
        room_players = [host_id] + [f"exp_{game_index}_{idx}" for idx in range(2, player_count + 1)]
        for seat_index, player_id in enumerate(room_players[1:], start=1):
            self.room_service.join_room(
                db,
                room.id,
                JoinRoomRequest(player_id=player_id, display_name=player_id, player_type="agent", seat_index=seat_index),
            )
        for player_id in room_players[1:]:
            self.room_service.set_ready(db, room.id, ReadyRequest(player_id=player_id, ready=True))
        self.room_service.set_ready(db, room.id, ReadyRequest(player_id=host_id, ready=True))
        game = self.game_service.start_game(db, room.id, host_id)

        invocations = db.query(AgentInvocationTable).filter(AgentInvocationTable.game_id == game.id).all()
        events = db.query(GameEventTable).filter(GameEventTable.game_id == game.id).all()
        fallback_count = sum(1 for row in invocations if row.fallback_used)
        avg_ms = mean([row.duration_ms for row in invocations]) if invocations else 0.0
        total_game_ms = round((perf_counter() - started) * 1000, 3)
        perf_json = self._aggregate_perf(perf_recorder.snapshot())
        issue_flags = []
        if fallback_count:
            issue_flags.append("fallback_used")
        if game.status != "FINISHED":
            issue_flags.append("unfinished_game")
        summary = ExperimentGameSummaryTable(
            run_id=run_id,
            game_id=game.id,
            room_id=room.id,
            seed=seed,
            winner=game.winner,
            rounds_played=game.round_number,
            event_count=len(events),
            invocation_count=len(invocations),
            fallback_count=fallback_count,
            invalid_action_count=sum(1 for row in invocations if row.error_text),
            avg_invocation_ms=avg_ms,
            total_game_ms=total_game_ms,
            perf_json=perf_json,
            issue_flags_json=issue_flags,
        )
        db.add(summary)
        db.flush()
        return {
            "game_id": game.id,
            "room_id": room.id,
            "winner": game.winner,
            "rounds_played": game.round_number,
            "event_count": len(events),
            "invocation_count": len(invocations),
            "fallback_count": fallback_count,
            "avg_invocation_ms": round(avg_ms, 3),
            "total_game_ms": total_game_ms,
            "perf_json": perf_json,
            "issue_flags_json": issue_flags,
        }

    def _aggregate_perf(self, snapshot: dict[str, list[float]]) -> dict:
        aggregated = {}
        for label, samples in snapshot.items():
            if not samples:
                continue
            sorted_samples = sorted(samples)
            p95_index = max(0, int(len(sorted_samples) * 0.95) - 1)
            aggregated[label] = {
                "count": len(samples),
                "avg_ms": round(mean(samples), 3),
                "max_ms": round(max(samples), 3),
                "p95_ms": round(sorted_samples[p95_index], 3),
            }
        return aggregated

    def _build_summary(self, db: Session, run_id: str, summaries: list[dict]) -> dict:
        game_rows = db.query(ExperimentGameSummaryTable).filter(ExperimentGameSummaryTable.run_id == run_id).all()
        winners = {}
        for row in game_rows:
            winners[row.winner or "unknown"] = winners.get(row.winner or "unknown", 0) + 1
        perf_rollup = {}
        for row in game_rows:
            for label, data in row.perf_json.items():
                perf_rollup.setdefault(label, []).append(data["avg_ms"])
        hottest = sorted(
            (
                {"module": label, "avg_ms": round(mean(values), 3)}
                for label, values in perf_rollup.items()
            ),
            key=lambda item: item["avg_ms"],
            reverse=True,
        )[:3]
        return {
            "run_id": run_id,
            "games_completed": len(game_rows),
            "winner_breakdown": winners,
            "avg_rounds": round(mean([row.rounds_played for row in game_rows]), 3) if game_rows else 0,
            "avg_events": round(mean([row.event_count for row in game_rows]), 3) if game_rows else 0,
            "avg_invocations": round(mean([row.invocation_count for row in game_rows]), 3) if game_rows else 0,
            "avg_invocation_ms": round(mean([row.avg_invocation_ms for row in game_rows]), 3) if game_rows else 0,
            "avg_total_game_ms": round(mean([row.total_game_ms for row in game_rows]), 3) if game_rows else 0,
            "fallback_rate": round(
                (sum(row.fallback_count for row in game_rows) / max(1, sum(row.invocation_count for row in game_rows))),
                4,
            ),
            "invalid_action_rate": round(
                (sum(row.invalid_action_count for row in game_rows) / max(1, sum(row.invocation_count for row in game_rows))),
                4,
            ),
            "top_hotspots": hottest,
            "sample_games": summaries[:5],
        }
