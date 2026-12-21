# American Dream: Road Trip Empire

An ATS 1.62-focused project for a separate, endlessly progressing Road Trip career.

## Scope
- Road Trip Car Mode only: Quick Jobs and Dispatch Market.
- Passenger-car courier jobs only; no truck freight, trailers, or car-carrier jobs.
- Infinite companion career levels with prestige titles every 100 levels.
- +50% static base payout tuning for Road Trip courier jobs.
- Level-based payout progression milestones from +0% at level 1 up to +200% extra at level 600 (companion estimate only; not injected into ATS).

## Economy mod
- `templates/car_economy_data.sii` is cross-checked against the public ATS Economy Equalizer Road Trip template (GPL-3.0); attribution and license are in `templates/NOTICE.txt` and `templates/LICENSE-GPL-3.0.txt`.
- `config/economy_overrides.json` raises only the four Road Trip Quick Job and Dispatch payout fields by 50%.
- `tools/build_mod.py` applies only explicitly configured numeric fields and packages a Road Trip-only `.scs` archive. It uses the bundled template; no user files are needed.
- The builder fails closed if a configured key is missing or duplicated.

The in-game economy mod applies a fixed +50% to the four Road Trip courier payout fields; native Courier Rating, delivery streaks, customer satisfaction and job-type bonuses remain intact. The companion separately estimates an additional level bonus using interpolated milestones: level 1 +0%, 10 +20%, 25 +35%, 50 +50%, 75 +65%, 100 +80%, 200 +110%, 300 +140%, 400 +160%, 500 +180%, and 600+ +200%. Because ATS does not read the companion's `career.json`, this level bonus is displayed as an estimate only and does not change the actual in-game payout. The combined estimate compares the static +50% mod and the companion level bonus against the unmodified base.

## Build the mod
From this directory:
```bash
python tools/build_mod.py --output American_Dream_Road_Trip_Empire.scs
```
The archive contains `manifest.sii` and `def/car_economy_data.sii`. Place it in the ATS mod folder and enable it in Mod Manager. Back up the profile or test on a separate profile first.

## Career and company companion
The companion saves to `career.json` next to the script. It does not modify ATS profiles or award native in-game XP/money. Business credits, fleet vehicles, branches and hired drivers are companion-only.

### Commands
```bash
python career.py status
python career.py complete --miles 120 --stars 5 --dispatch
python career.py company-name --name "Northern Star Transport"
python career.py fleet-buy --count 1
python career.py branch-open --name "Vilnius Hub" --region "Baltics"
python career.py driver-hire --name "Alex" --skill 3
python career.py week-close --weeks 1
```

- Deliveries earn XP and business credits. Distance, quality, damage and Dispatch affect rewards.
- Fleet vehicles cost 2,500 credits for the first additional vehicle, with each later vehicle costing 2,500 more than the previous one.
- Opening a branch costs 8,000 credits; each additional branch costs 3,000 more. Duplicate branch names are rejected.
- Hiring a driver costs 5,000 credits; each later hire costs 2,500 more. Skill adds 1,000 credits per level above 1. Choose skill 1 (rookie) through 5 (expert); duplicate names are rejected.
- Driver weekly revenue scales from 850 credits at skill 1 to 1,450 at skill 5; salary scales from 400 to 800 credits. Better drivers earn more but also cost more to employ. Each vehicle supports one active driver: only the first drivers up to fleet capacity earn revenue, receive wages and gain experience. Additional hired drivers remain idle until another vehicle is purchased.
- Drivers gain experience while the company operates: after every 10 working weeks, a driver gains one skill level, up to level 5. Their higher revenue and salary apply from the following week. The status report shows weeks remaining to promotion.
- Each driver can have a specialty: `balanced` (standard rates), `careful` (+8% revenue, +5% salary), `efficient` (−15% salary at standard revenue), or `express` (+15% revenue, +12% salary). Choose one when hiring with `--specialty`; existing saves default to `balanced`.
- Example: `python career.py driver-hire --name "Morgan" --skill 3 --specialty careful`. Specialties affect only the offline company simulation.
- Each branch generates 500 credits revenue and 250 credits operating costs per week. Each fleet vehicle, including the initial vehicle, costs 75 credits per week to maintain. Weekly reports separate active and idle drivers, driver wages, branch costs and fleet maintenance; an oversized fleet can therefore run at a loss until it has enough work. This is a simple companion economy simulation, not ATS activity.
- Existing version 1–5 saves are upgraded to version 6. Existing drivers are retained; old records default to balanced specialty. Level-based payout estimates are calculated from the saved career level and require no save migration.

## Tests
```bash
python -m unittest discover -s tests -v
```
GitHub Actions runs the unit tests on pushes and pull requests.

## Validation note
Economy field names and baseline values were cross-checked against a public ATS 1.62-compatible Road Trip implementation and template. The mod has not yet been launched inside ATS 1.62; in-game load behavior and displayed payout changes remain unverified. Re-check the definition after game updates.
