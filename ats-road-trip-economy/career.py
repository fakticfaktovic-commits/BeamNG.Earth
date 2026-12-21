#!/usr/bin/env python3
"""Offline companion career tracker for ATS Road Trip Empire.

This program does not hook into ATS or alter in-game payouts. It records
deliveries entered by the player and runs an independent career and business.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

SAVE = Path(__file__).with_name("career.json")
VERSION = 2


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
    prestige = (level - 1) // 100
    base = titles[min((level - 1) // 10, len(titles) - 1)]
    return f"{base} • Prestige {prestige}" if prestige else base


def new_career() -> dict:
    return {"version": VERSION, "level": 1, "xp": 0, "total_xp": 0,
            "deliveries": 0, "perfect_streak": 0, "best_streak": 0,
            "earned_miles": 0, "dispatch_jobs": 0,
            "business_funds": 0, "fleet_vehicles": 1}


def load() -> dict:
    if not SAVE.exists():
        return new_career()
    data = json.loads(SAVE.read_text(encoding="utf-8"))
    if data.get("version") == 1:
        data.update({"version": VERSION, "business_funds": 0, "fleet_vehicles": 1})
    elif data.get("version") != VERSION:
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
    if not math.isfinite(miles) or miles < 0:
        raise ValueError("Miles must be a finite, non-negative number.")
    distance = miles
    base = 100 + int(distance * 0.35)
    quality = {1: 0.45, 2: 0.60, 3: 0.75, 4: 0.90, 5: 1.20}.get(stars, 0.75)
    if damaged:
        quality *= 0.65
    if dispatch:
        quality *= 1.10
    return max(25, round(base * quality))


def business_income(miles: float, stars: int, dispatch: bool, damaged: bool) -> int:
    """Independent companion credits; these are not ATS money."""
    if not math.isfinite(miles) or miles < 0:
        raise ValueError("Miles must be a finite, non-negative number.")
    quality = {1: 0.50, 2: 0.65, 3: 0.80, 4: 1.0, 5: 1.25}.get(stars, 0.80)
    if damaged:
        quality *= 0.60
    if dispatch:
        quality *= 1.15
    return max(10, round((40 + miles * 0.20) * quality))


def fleet_purchase_cost(current_fleet: int, count: int = 1) -> int:
    if current_fleet < 1 or count < 1:
        raise ValueError("Fleet and purchase count must be positive.")
    return sum(2500 * (current_fleet + offset) for offset in range(count))


def buy_vehicles(data: dict, count: int = 1) -> int:
    cost = fleet_purchase_cost(data["fleet_vehicles"], count)
    if data["business_funds"] < cost:
        raise ValueError(f"Not enough business funds: need {cost}, have {data['business_funds']}.")
    data["business_funds"] -= cost
    data["fleet_vehicles"] += count
    return cost


def payout_progression_bonus(level: int) -> float:
    """Soft-capped bonus: approaches +20%, never grows without bound."""
    steps = max(0, level - 1)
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
    print(f"Business funds: {data['business_funds']} credits (companion only)")
    print(f"Company fleet: {data['fleet_vehicles']} vehicle(s)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Road Trip Empire career companion")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    complete = sub.add_parser("complete")
    complete.add_argument("--miles", type=float, required=True)
    complete.add_argument("--stars", type=int, choices=range(1, 6), required=True)
    complete.add_argument("--dispatch", action="store_true")
    complete.add_argument("--damaged", action="store_true")
    fleet = sub.add_parser("fleet-buy")
    fleet.add_argument("--count", type=int, default=1)
    args = parser.parse_args()
    data = load()
    if args.command == "status":
        status(data)
        return
    if args.command == "fleet-buy":
        try:
            cost = buy_vehicles(data, args.count)
        except ValueError as exc:
            parser.error(str(exc))
        save(data)
        print(f"Added {args.count} vehicle(s) to the company fleet for {cost} companion credits.")
        status(data)
        return
    try:
        gained_xp = delivery_xp(args.miles, args.stars, args.dispatch, args.damaged)
        income = business_income(args.miles, args.stars, args.dispatch, args.damaged)
    except ValueError as exc:
        parser.error(str(exc))
    data["deliveries"] += 1
    data["earned_miles"] += round(args.miles)
    data["business_funds"] += income
    if args.dispatch:
        data["dispatch_jobs"] += 1
    if args.stars == 5 and not args.damaged:
        data["perfect_streak"] += 1
    else:
        data["perfect_streak"] = 0
    data["best_streak"] = max(data["best_streak"], data["perfect_streak"])
    gained_levels = add_xp(data, gained_xp)
    save(data)
    print(f"Delivery recorded: +{gained_xp} XP, +{income} business credits")
    if gained_levels:
        print("LEVEL UP: " + ", ".join(str(x) for x in gained_levels))
    status(data)


if __name__ == "__main__":
    main()
