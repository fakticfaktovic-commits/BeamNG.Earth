# American Dream: Road Trip Empire

An ATS 1.62-focused project for a separate, endlessly progressing Road Trip career.

## Scope
- Road Trip Car Mode only: Quick Jobs and Dispatch Market.
- Driver-on-demand / passenger-car delivery career.
- No edits to truck freight, trailers, or car-carrier jobs.
- Infinite career levels with prestige titles every 100 levels.
- Conservative, diminishing progression bonus; no runaway exponential payouts.

## Current status
**Prototype foundation — not yet a release-ready .scs mod.**

SCS documents that Road Trip progression is based on Courier Rating, customer reviews and Perfect Delivery Streak, and that there is no separate XP system. Our independent level system therefore needs a companion component unless the game exposes a supported in-game hook. The game payout patch also needs validation against the exact 1.62 Road Trip DLC job definitions before it is advertised as working.

## Career prototype
Run:
```bash
python career.py status
python career.py complete --miles 120 --stars 5 --dispatch
```
The companion stores its own progress in `career.json` next to the script. It does not modify the ATS profile or claim to award in-game money/XP.

## Planned integration
1. Inspect the installed 1.62 Road Trip DLC definitions and identify the exact job archetypes used by Ford and RAM/Dodge packs.
2. Generate a narrowly scoped economy override for those definitions only.
3. Validate SII syntax, payout ranges, and that truck-market definitions remain untouched.
4. Package the result as an installable `.scs` archive.
5. Keep the companion career tracker optional and clearly separate from the game's native Courier Rating.

## Balance targets
- Standard passenger-car delivery: about +25% baseline.
- Long-distance: about +30%.
- Urgent / high-value / demanding deliveries: about +35–40%.
- Progression bonus grows slowly and has a soft cap, while XP and level continue forever.

ATS 1.62 released on 2026-11-03. Re-check definitions after game/DLC updates.
