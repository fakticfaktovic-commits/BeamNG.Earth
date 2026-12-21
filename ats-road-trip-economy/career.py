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
VERSION = 6


def xp_to_next(level: int) -> int:
    return 500 + 125 * max(0, level - 1) + 8 * max(0, level - 1) ** 2


def title_for(level: int) -> str:
    titles = ["Independent Driver", "Trusted Courier", "Private Carrier",
              "Fleet Owner", "Regional Operator", "National Carrier",
              "Continental Logistics", "Automotive Empire"]
    if level <= 0:
        return titles[0]
    prestige = (level - 1) // 100
    base = titles[min((level - 1) // 10, len(titles) - 1)]
    return f"{base} • Prestige {prestige}" if prestige else base


def new_career() -> dict:
    return {"version": VERSION, "level": 1, "xp": 0, "total_xp": 0,
            "deliveries": 0, "perfect_streak": 0, "best_streak": 0,
            "earned_miles": 0, "dispatch_jobs": 0, "business_funds": 0,
            "fleet_vehicles": 1, "company_name": "Road Trip Transport",
            "branches": [], "drivers": [], "weeks_operated": 0}


def load() -> dict:
    if not SAVE.exists():
        return new_career()
    data = json.loads(SAVE.read_text(encoding="utf-8"))
    version = data.get("version")
    if version not in range(1, VERSION + 1):
        raise SystemExit("Unsupported career save version.")
    if version == 1:
        data.update({"business_funds": 0, "fleet_vehicles": 1})
    if version < 3:
        data.update({"company_name": "Road Trip Transport", "branches": [],
                     "drivers": [], "weeks_operated": 0})
    data["drivers"] = [
        {"name": d["name"], "skill": max(1, min(5, int(d.get("skill", 1)))),
         "experience_weeks": max(0, int(d.get("experience_weeks", 0))),
         "specialty": d.get("specialty", "balanced")
         if d.get("specialty", "balanced") in ("balanced", "careful", "efficient", "express")
         else "balanced"}
        for d in data.get("drivers", [])
    ]
    data["version"] = VERSION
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
    base = 100 + int(miles * 0.35)
    quality = {1: 0.45, 2: 0.60, 3: 0.75, 4: 0.90, 5: 1.20}.get(stars, 0.75)
    if damaged:
        quality *= 0.65
    if dispatch:
        quality *= 1.10
    return max(25, round(base * quality))


def business_income(miles: float, stars: int, dispatch: bool, damaged: bool) -> int:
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


def rename_company(data: dict, name: str) -> None:
    name = " ".join(name.split())
    if not name or len(name) > 48:
        raise ValueError("Company name must contain 1–48 characters.")
    data["company_name"] = name


def branch_open_cost(branch_count: int) -> int:
    if branch_count < 0:
        raise ValueError("Branch count cannot be negative.")
    return 8000 + 3000 * branch_count


def open_branch(data: dict, name: str, region: str) -> int:
    name, region = " ".join(name.split()), " ".join(region.split())
    if not name or not region or len(name) > 40 or len(region) > 40:
        raise ValueError("Branch name and region must contain 1–40 characters.")
    if any(b["name"].casefold() == name.casefold() for b in data["branches"]):
        raise ValueError("A branch with that name already exists.")
    cost = branch_open_cost(len(data["branches"]))
    if data["business_funds"] < cost:
        raise ValueError(f"Not enough business funds: need {cost}, have {data['business_funds']}.")
    data["business_funds"] -= cost
    data["branches"].append({"name": name, "region": region})
    return cost


def driver_hire_cost(driver_count: int) -> int:
    if driver_count < 0:
        raise ValueError("Driver count cannot be negative.")
    return 5000 + 2500 * driver_count


SPECIALTIES = {
    "balanced": {"revenue": 1.00, "salary": 1.00},
    "careful": {"revenue": 1.08, "salary": 1.05},
    "efficient": {"revenue": 1.00, "salary": 0.85},
    "express": {"revenue": 1.15, "salary": 1.12},
}


def driver_weekly_revenue(skill: int, specialty: str = "balanced") -> int:
    if skill not in range(1, 6):
        raise ValueError("Driver skill must be between 1 and 5.")
    if specialty not in SPECIALTIES:
        raise ValueError("Unknown driver specialty.")
    return round((700 + 150 * skill) * SPECIALTIES[specialty]["revenue"])


def driver_weekly_salary(skill: int, specialty: str = "balanced") -> int:
    if skill not in range(1, 6):
        raise ValueError("Driver skill must be between 1 and 5.")
    if specialty not in SPECIALTIES:
        raise ValueError("Unknown driver specialty.")
    return round((300 + 100 * skill) * SPECIALTIES[specialty]["salary"])


def hire_driver(data: dict, name: str, skill: int = 1, specialty: str = "balanced") -> int:
    name = " ".join(name.split())
    if not name or len(name) > 40:
        raise ValueError("Driver name must contain 1–40 characters.")
    if skill not in range(1, 6):
        raise ValueError("Driver skill must be between 1 and 5.")
    if specialty not in SPECIALTIES:
        raise ValueError("Unknown driver specialty.")
    if any(d["name"].casefold() == name.casefold() for d in data["drivers"]):
        raise ValueError("A driver with that name is already hired.")
    cost = driver_hire_cost(len(data["drivers"])) + 1000 * (skill - 1)
    if data["business_funds"] < cost:
        raise ValueError(f"Not enough business funds: need {cost}, have {data['business_funds']}.")
    data["business_funds"] -= cost
    data["drivers"].append({"name": name, "skill": skill, "experience_weeks": 0,
                            "specialty": specialty})
    return cost


def close_business_week(data: dict, weeks: int = 1) -> dict:
    if weeks < 1 or weeks > 520:
        raise ValueError("Weeks must be between 1 and 520.")
    driver_revenue = driver_wages = 0
    promotions = []
    active_driver_count = min(len(data["drivers"]), data.get("fleet_vehicles", 1))
    active_drivers = data["drivers"][:active_driver_count]
    for _ in range(weeks):
        for driver in active_drivers:
            skill = driver.get("skill", 1)
            specialty = driver.get("specialty", "balanced")
            driver_revenue += driver_weekly_revenue(skill, specialty)
            driver_wages += driver_weekly_salary(skill, specialty)
            if skill < 5:
                driver["experience_weeks"] = driver.get("experience_weeks", 0) + 1
                if driver["experience_weeks"] >= 10:
                    driver["experience_weeks"] = 0
                    driver["skill"] = skill + 1
                    promotions.append({"name": driver["name"], "skill": skill + 1})
    branch_revenue = len(data["branches"]) * 500 * weeks
    branch_costs = len(data["branches"]) * 250 * weeks
    fleet_maintenance = data.get("fleet_vehicles", 1) * 75 * weeks
    revenue = driver_revenue + branch_revenue
    expenses = driver_wages + branch_costs + fleet_maintenance
    net = revenue - expenses
    data["business_funds"] += net
    data["weeks_operated"] += weeks
    return {"weeks": weeks, "revenue": revenue, "expenses": expenses, "net": net,
            "driver_revenue": driver_revenue, "driver_wages": driver_wages,
            "branch_revenue": branch_revenue, "branch_costs": branch_costs,
            "fleet_maintenance": fleet_maintenance, "active_drivers": active_driver_count,
            "idle_drivers": len(data["drivers"]) - active_driver_count,
            "promotions": promotions}


def payout_progression_bonus(level: int) -> float:
    """Extra level-based payout estimate, separate from the static +50% mod.

    Values are interpolated between milestone levels and capped at +200%.
    This is a companion estimate; ATS itself does not read career.json.
    """
    if level < 1:
        raise ValueError("Career level must be at least 1.")
    milestones = (
        (1, 0.00), (10, 0.20), (25, 0.35), (50, 0.50),
        (75, 0.65), (100, 0.80), (200, 1.10), (300, 1.40),
        (400, 1.60), (500, 1.80), (600, 2.00),
    )
    for (low_level, low_bonus), (high_level, high_bonus) in zip(milestones, milestones[1:]):
        if level <= high_level:
            progress = (level - low_level) / (high_level - low_level)
            return low_bonus + progress * (high_bonus - low_bonus)
    return milestones[-1][1]


def status(data: dict) -> None:
    need = xp_to_next(data["level"])
    pct = 100 * data["xp"] / need
    bonus = payout_progression_bonus(data["level"]) * 100
    total_bonus = (1.50 * (1 + bonus / 100) - 1) * 100
    print(f"{data['company_name']} — Level {data['level']}")
    print(f"Rank: {title_for(data['level'])}")
    print(f"XP: {data['xp']} / {need} ({pct:.1f}%)")
    print(f"Level bonus estimate: +{bonus:.1f}% on top of the static +50% mod")
    print(f"Combined payout estimate: +{total_bonus:.1f}% vs. unmodified base")
    print("Note: level scaling is companion-only; ATS in-game payouts remain at the static mod rate.")
    print(f"Deliveries: {data['deliveries']} | Miles: {data['earned_miles']}")
    print(f"Perfect streak: {data['perfect_streak']} (best {data['best_streak']})")
    print(f"Dispatch jobs: {data['dispatch_jobs']}")
    print(f"Business funds: {data['business_funds']} credits (companion only)")
    print(f"Fleet: {data['fleet_vehicles']} vehicle(s) | Branches: {len(data['branches'])}")
    print(f"Drivers: {len(data['drivers'])} | Weeks operated: {data['weeks_operated']}")
    for branch in data["branches"]:
        print(f"  Branch: {branch['name']} — {branch['region']}")
    for driver in data["drivers"]:
        skill = driver.get("skill", 1)
        experience = driver.get("experience_weeks", 0)
        progress = f" | Promotion in {10 - experience} week(s)" if skill < 5 else " | Max skill"
        print(f"  Driver: {driver['name']} | Skill {skill}/5 | "
              f"Specialty {driver.get('specialty', 'balanced')} | "
              f"Weekly salary {driver_weekly_salary(skill, driver.get('specialty', 'balanced'))} | "
              f"Weekly revenue {driver_weekly_revenue(skill, driver.get('specialty', 'balanced'))}{progress}")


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
    company = sub.add_parser("company-name")
    company.add_argument("--name", required=True)
    branch = sub.add_parser("branch-open")
    branch.add_argument("--name", required=True)
    branch.add_argument("--region", required=True)
    driver = sub.add_parser("driver-hire")
    driver.add_argument("--name", required=True)
    driver.add_argument("--skill", type=int, choices=range(1, 6), default=1,
                        help="Driver skill from 1 (rookie) to 5 (expert)")
    driver.add_argument("--specialty", choices=tuple(SPECIALTIES), default="balanced",
                        help="Driver specialty: balanced, careful, efficient or express")
    week = sub.add_parser("week-close")
    week.add_argument("--weeks", type=int, default=1)
    args = parser.parse_args()
    data = load()
    try:
        if args.command == "status":
            status(data)
            return
        if args.command == "company-name":
            rename_company(data, args.name)
            message = f"Company renamed to {data['company_name']}."
        elif args.command == "fleet-buy":
            cost = buy_vehicles(data, args.count)
            message = f"Added {args.count} vehicle(s) for {cost} companion credits."
        elif args.command == "branch-open":
            cost = open_branch(data, args.name, args.region)
            message = f"Opened branch {args.name} in {args.region} for {cost} credits."
        elif args.command == "driver-hire":
            cost = hire_driver(data, args.name, args.skill, args.specialty)
            message = (f"Hired {args.name} (skill {args.skill}/5, "
                       f"{args.specialty}) for {cost} credits.")
        elif args.command == "week-close":
            report = close_business_week(data, args.weeks)
            message = (f"Closed {report['weeks']} week(s): revenue {report['revenue']}, "
                       f"expenses {report['expenses']}, net +{report['net']} credits. "
                       f"Drivers: {report['driver_revenue']} revenue / "
                       f"{report['driver_wages']} wages; branches: "
                       f"{report['branch_revenue']} revenue / {report['branch_costs']} costs; "
                       f"fleet maintenance {report['fleet_maintenance']}.")
            if report["promotions"]:
                promoted = ", ".join(f"{p['name']} → skill {p['skill']}" for p in report["promotions"])
                message += f" Promotions: {promoted}."
        else:
            gained_xp = delivery_xp(args.miles, args.stars, args.dispatch, args.damaged)
            income = business_income(args.miles, args.stars, args.dispatch, args.damaged)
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
            return
    except ValueError as exc:
        parser.error(str(exc))
    save(data)
    print(message)
    status(data)


if __name__ == "__main__":
    main()
