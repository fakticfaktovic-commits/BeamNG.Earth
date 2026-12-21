# American Dream: Road Trip Empire

An ATS 1.62-focused project for a separate, endlessly progressing Road Trip career.

## Scope
- Road Trip Car Mode only: Quick Jobs and Dispatch Market.
- Passenger-car courier jobs only; no truck freight, trailers, or car-carrier jobs.
- Infinite companion career levels with prestige titles every 100 levels.
- Moderate +20% base payout tuning for Road Trip courier jobs.

## Current implementation
- `templates/car_economy_data.sii`: bundled Road Trip economy definition template. Its structure and baseline values were checked against the public ATS Economy Equalizer project (GPL-3.0); see `templates/NOTICE.txt` and `templates/LICENSE-GPL-3.0.txt`.
- `config/economy_overrides.json`: raises only the four verified Road Trip payout fields by 20%:
  - `quick_job_revenue_fixed`
  - `quick_job_revenue_coef_per_km`
  - `dispatch_job_revenue_fixed`
  - `dispatch_job_revenue_coef_per_km`
- `tools/build_mod.py`: applies only explicit configured fields and packages a Road Trip-only `.scs` archive. It uses the bundled template by default, so no files need to be uploaded.
- The builder fails closed if any configured key is missing or duplicated.

The +20% is a flat base compensation adjustment; native Courier Rating, delivery streaks, customer satisfaction and job-type bonuses remain intact. This is separate from the independent infinite-level companion tracker.

## Build the mod
From this directory:
```bash
python tools/build_mod.py --output American_Dream_Road_Trip_Empire.scs
```
The resulting archive contains only `manifest.sii` and `def/car_economy_data.sii`. Place it in the ATS mod folder and enable it in Mod Manager. Back up the profile or test on a separate profile first.

## Career and company companion
The companion stores progress in `career.json` next to the script. It does not modify the ATS profile or award native in-game XP/money.

```bash
python career.py status
python career.py complete --miles 120 --stars 5 --dispatch
python career.py fleet-buy --count 1
```

Each entered delivery earns companion XP and separate **business credits**. Distance, delivery rating, damage and Dispatch status affect the reward. Credits can be invested in a growing company fleet. The first additional vehicle costs 2,500 credits; each later purchase costs 2,500 more than the previous one. These credits and vehicles exist only in the companion career, not in ATS.

Existing version 1 career saves are upgraded automatically when loaded; their level, XP and delivery statistics are retained.

## Tests
```bash
python -m unittest discover -s tests -v
```
GitHub Actions runs the unit tests on pushes and pull requests.

## Important validation note
The economy field names and baseline values were cross-checked against a public ATS 1.62-compatible Road Trip economy implementation and its bundled template. This project has not yet been launched inside ATS 1.62, so in-game load behavior and exact displayed payout changes remain unverified. If SCS changes the definition in a later patch, re-check the template before rebuilding.
