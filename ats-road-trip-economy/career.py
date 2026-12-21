#!/usr/bin/env python3
"""Offline companion career tracker for ATS Road Trip Empire.

This prototype does not hook into ATS or alter in-game payouts. It records
completed deliveries entered by the player and computes an independent career.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SAVE = Path(__file__).with_name("career.json")
VERSION = 1


def xp_to_next(level: int) -> int:
    """Unbounded, gently accelerating XP curve."""
    return 500 + 125 * max(0, level - 1) + 8 * max(0, level - 1) ** 2


def title_for(level: int) -> str:
    titles = [
        "Independent Driver", "Trusted Courier", "Private Carrier",
        "Fleet Owner", "Regional Operator", "National Carrier",
        "Continental Logistics", "Automotive Empire",
    ]
    if level <= 0:
        return titles[0]
    prestige, tier = divmod(level - 1, 100)
    base = titles[min((level - 1) // 10, len(titles) - 1)]
    return f"{base} • Prestige {prestige}" if prestige else base


def load() -> dict:
    if not SAVE.exists():
        return {"version": VERSION, "level": 1, "xp": 0, "total_xp": 0,
                "deliveries": 0, "perfect_streak": 0, "best_streak": 0,
                "earned_miles": 0, "dispatch_jobs": 0}
    data = json.loads(SAVE.read_text(encoding="utf-8"))
    if data.get("version") != VERSION:
        raise SystemExit("Unsupported career save version.")
    return data


def save(data: dict) -> None:
    SAVE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def add_xp(data: dict, amount: int) -> list[int]:
    data["xp"] += amount
    data["total_xp"] += amount
    gained = []
    while data["xp"] >= xp_to_next(data["level"]):
        data["xp"] -= xp_to_next(data["level"])
        data["level"] += 1
        gained.append(data["level"])
    return gained


def delivery_xp(miles: float, stars: int, dispatch: bool, damaged: bool) -> int:
    distance = max(0.0, miles)
    base = 100 + int(distance * 0.35)
    quality = {1: 0.45, 2: 0.60, 3: 0.75, 4: 0.90, 5: 1.20}.get(stars, 0.75)
    if damaged:
        quality *= 0.65
    if dispatch:
        quality *= 1.10
    return max(25, round(base * quality))


def payout_progression_bonus(level: int) -> float:
    """Soft-capped bonus: approaches +20%, never grows without bound."""
    steps = max(0, level - 1)
    # Rational soft cap stays strictly below 20% at every finite level.
    return 0.20 * steps / (steps + 35.0)


def status(data: dict) -> None:
    need = xp_to_next(data["level"])
    pct = 100 * data["xp"] / need
    bonus = payout_progression_bonus(data["level"]) * 100
    print(f"Road Trip Empire — Level {data['level']}")
    print(f"Rank: {title_for(data['level'])}")
    print(f"XP: {data['xp']} / {need} ({pct:.1f}%)")
    print(f"Career payout bonus target: +{bonus:.1f}% (companion estimate only)")
    print(f"Deliveries: {data['deliveries']} | Miles: {data['earned_miles']}")
    print(f"Perfect streak: {data['perfect_streak']} (best {data['best_streak']})")
    print(f"Dispatch jobs: {data['dispatch_jobs']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Road Trip Empire career companion")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    complete = sub.add_parser("complete")
    complete.add_argument("--miles", type=float, required=True)
    complete.add_argument("--stars", type=int, choices=range(1, 6), required=True)
    complete.add_argument("--dispatch", action="store_true")
    complete.add_argument("--damaged", action="store_true")
    args = parser.parse_args()
    data = load()
    if args.command == "status":
        status(data)
        return
    gained_xp = delivery_xp(args.miles, args.stars, args.dispatch, args.damaged)
    data["deliveries"] += 1
    data["earned_miles"] += round(max(0, args.miles))
    if args.dispatch:
        data["dispatch_jobs"] += 1
    if args.stars == 5 and not args.damaged:
        data["perfect_streak"] += 1
    else:
        data["perfect_streak"] = 0
    data["best_streak"] = max(data["best_streak"], data["perfect_streak"])
    gained_levels = add_xp(data, gained_xp)
    save(data)
    print(f"Delivery recorded: +{gained_xp} XP")
    if gained_levels:
        print("LEVEL UP: " + ", ".join(str(x) for x in gained_levels))
    status(data)


if __name__ == "__main__":
    main()
