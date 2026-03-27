from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.db.session import Base, SessionLocal, engine
from app.db.tables import AssassinationActionTable, GameEventTable, GameTable, ProposalTable, QuestActionTable, VoteTable
from app.schemas.experiment import ExperimentRunRequest
from app.services.experiment_service import ExperimentService
from app.services.replay_service import ReplayService


def build_report(db, game_id: str) -> dict:
    game = db.query(GameTable).filter(GameTable.id == game_id).one()
    replay = ReplayService().get_replay(db, game_id)
    proposals = db.query(ProposalTable).filter(ProposalTable.game_id == game_id).order_by(ProposalTable.id.asc()).all()
    votes = db.query(VoteTable).filter(VoteTable.game_id == game_id).order_by(VoteTable.id.asc()).all()
    quests = db.query(QuestActionTable).filter(QuestActionTable.game_id == game_id).order_by(QuestActionTable.id.asc()).all()
    assassinations = db.query(AssassinationActionTable).filter(AssassinationActionTable.game_id == game_id).order_by(AssassinationActionTable.id.asc()).all()
    events = db.query(GameEventTable).filter(GameEventTable.game_id == game_id).order_by(GameEventTable.seq.asc()).all()

    consistency_checks = {
        "proposal_events_match_rows": len([e for e in events if e.event_type == "team_proposed"]) == len(proposals),
        "vote_reveals_match_rounds": len([e for e in events if e.event_type == "vote_revealed"]) == len({row.round_number for row in votes}),
        "quest_results_match_rounds": len([e for e in events if e.event_type == "quest_result_revealed"]) == len({row.round_number for row in quests}),
        "assassination_events_match_rows": len([e for e in events if e.event_type == "assassination_revealed"]) == len(assassinations),
        "game_over_event_present": any(e.event_type == "game_over" for e in events),
        "replay_event_count_matches_db": len(replay.events) == len(events),
        "replay_last_event_is_terminal": replay.events[-1].type in {"game_over", "roles_revealed"} if replay.events else False,
    }

    return {
        "game_id": game.id,
        "status": game.status,
        "phase": game.current_phase,
        "winner": game.winner,
        "round_number": game.round_number,
        "proposal_count": len(proposals),
        "vote_count": len(votes),
        "quest_action_count": len(quests),
        "assassination_count": len(assassinations),
        "event_count": len(events),
        "replay_event_count": len(replay.events),
        "consistency_checks": consistency_checks,
        "all_checks_passed": all(consistency_checks.values()),
        "sample_events": [
            {
                "seq": event.seq,
                "type": event.event_type,
                "round_number": event.round_number,
                "phase": event.phase,
                "payload": event.payload_json,
            }
            for event in events[:12]
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one full agent-vs-agent Avalon game and verify replay consistency.")
    parser.add_argument("--reset-db", action="store_true")
    parser.add_argument("--output", default="")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    if args.reset_db:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    service = ExperimentService()
    run = service.create_run(
        db,
        ExperimentRunRequest(requested_games=1, player_count=5, seed_start=args.seed, seed_count=1),
    )
    game_id = run.summary_json["sample_games"][0]["game_id"]
    report = {
        "run_id": run.id,
        "summary": run.summary_json,
        "verification": build_report(db, game_id),
    }
    serialized = json.dumps(report, indent=2, ensure_ascii=False)
    print(serialized)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(serialized, encoding="utf-8")


if __name__ == "__main__":
    main()
