"""Evaluate one checkpoint in ten balanced five-minute RocketSim v3 matches."""
import argparse
import contextlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from v3_rlbot_eval import run_match


def evaluate(checkpoint, opponent, seed):
    games = []
    with open(os.devnull, "w") as quiet:
        for i in range(10):
            blue, orange = ("ours", opponent) if i < 5 else (opponent, "ours")
            with contextlib.redirect_stdout(quiet):
                result = run_match(blue, orange, seed + i, 300, checkpoint)
            side = 0 if blue == "ours" else 1
            ours, theirs = result["score"][side], result["score"][1 - side]
            our_stats, their_stats = result["per_team"][side], result["per_team"][1 - side]
            games.append({"seed": seed + i, "side": "Blue" if blue == "ours" else "Orange",
                          "ours": ours, "opponent": theirs,
                          "opponent_scripted_kickoff_ticks": result["scripted_kickoff_ticks"][1 - side],
                          "our_touches": our_stats["touch"],
                          "kickoff_first_touches": [our_stats["kickoff_first_touch"], their_stats["kickoff_first_touch"]],
                          "early_goals": [our_stats["goals_within_five_seconds_of_kickoff"],
                                          their_stats["goals_within_five_seconds_of_kickoff"]]})
    wins = sum(game["ours"] > game["opponent"] for game in games)
    goal_diff = sum(game["ours"] - game["opponent"] for game in games)
    return {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "physics": "RocketSim v3", "checkpoint": str(checkpoint),
            "opponent": opponent, "games": games, "wins": wins,
            "win_rate": wins / len(games), "goal_differential": goal_diff,
            "beaten": wins >= 6 and goal_diff > 0 and all(
                game["opponent_scripted_kickoff_ticks"] > 0 for game in games)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("opponent", choices=("element", "necto", "nexto"))
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(args.checkpoint, args.opponent, args.seed)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
