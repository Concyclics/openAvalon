from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.db.session import Base, SessionLocal, engine
from app.db.tables import ExperimentGameSummaryTable
from app.schemas.experiment import ExperimentRunRequest
from app.services.experiment_service import ExperimentService


def main() -> None:
    parser = argparse.ArgumentParser(description="Run openAvalon experiments.")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--player-count", type=int, default=5)
    parser.add_argument("--seed-start", type=int, default=1)
    parser.add_argument("--seed-count", type=int, default=3)
    parser.add_argument("--output", default="")
    parser.add_argument("--reset-db", action="store_true")
    args = parser.parse_args()

    if args.reset_db:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        service = ExperimentService()
        run = service.create_run(
            db,
            ExperimentRunRequest(
                requested_games=args.games,
                player_count=args.player_count,
                seed_start=args.seed_start,
                seed_count=args.seed_count,
            ),
        )
        db.commit()
        game_rows = db.query(ExperimentGameSummaryTable).filter(ExperimentGameSummaryTable.run_id == run.id).all()
        payload = {
            "run_id": run.id,
            "status": run.status,
            "summary_json": run.summary_json,
            "game_summaries": [
                {
                    "game_id": row.game_id,
                    "room_id": row.room_id,
                    "seed": row.seed,
                    "winner": row.winner,
                    "rounds_played": row.rounds_played,
                    "event_count": row.event_count,
                    "invocation_count": row.invocation_count,
                    "fallback_count": row.fallback_count,
                    "invalid_action_count": row.invalid_action_count,
                    "avg_invocation_ms": row.avg_invocation_ms,
                    "total_game_ms": row.total_game_ms,
                    "perf_json": row.perf_json,
                    "issue_flags_json": row.issue_flags_json,
                }
                for row in game_rows
            ],
        }
        serialized = json.dumps(payload, indent=2)
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(serialized, encoding="utf-8")
        print(serialized)
    finally:
        db.close()


if __name__ == "__main__":
    main()
