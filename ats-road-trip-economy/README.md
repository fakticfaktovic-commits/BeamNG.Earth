# American Dream: Road Trip Empire

An ATS 1.62-focused project for a separate, endlessly progressing Road Trip career.

## Scope
- Road Trip Car Mode only: Quick Jobs and Dispatch Market.
- Driver-on-demand / passenger-car delivery career.
- No edits to truck freight, trailers, or car-carrier jobs.
- Infinite career levels with prestige titles every 100 levels.
- Conservative, diminishing progression bonus; no runaway exponential payouts.

## Current status
**Prototype foundation + first economy build pipeline. Not yet a release-ready \`.scs\` mod.**

Road Trip has a dedicated \`def/car_economy_data.sii\` definition file. The builder now targets only that file and creates a small \`.scs\` archive containing the Road Trip economy override and manifest. It never writes to the truck economy definition.

The override list is intentionally empty until the exact ATS 1.62 file is inspected. The builder fails closed if a configured key is absent or duplicated; it does not invent SII attributes or silently produce a misleading package.

SCS documents native Road Trip progression through Courier Rating, customer reviews and Perfect Delivery Streak. The independent XP/level system remains a companion feature; it is not represented as native ATS XP or money.

## Career companion
Run:
\`\`\`
python career.py status
python career.py complete --miles 120 --stars 5 --dispatch
\`\`\`
The companion stores progress in \`career.json\` next to the script. It does not modify the ATS profile or claim to award in-game money/XP.

## Build the economy package (after extracting the game definition)
\`\`\`
python tools/build_mod.py --input path/to/car_economy_data.sii --output American_Dream_Road_Trip_Empire.scs
\`\`\`

Only after the exact 1.62 file has been inspected, add verified numeric keys to \`config/economy_overrides.json\` under \`multipliers\`, for example:
\`\`\`json
{
  "schema_version": 1,
  "multipliers": {
    "VERIFIED_ROAD_TRIP_KEY": 1.25
  }
}
\`\`\`
The example key is a placeholder, not a real ATS attribute. Do not use it as-is.

Run tests:
\`\`\`
python -m unittest discover -s tests -v
\`\`\`

## Next integration steps
1. Inspect ATS 1.62 \`def/car_economy_data.sii\` and identify the real payout controls.
2. Determine whether the Ford and RAM/Dodge DLCs share the same Road Trip economy definition or need separate scoped overrides.
3. Set conservative payout multipliers and validate the resulting ranges.
4. Build and validate the \`.scs\` archive, then test on a backup profile.
5. Keep the companion career tracker optional and separate from native Courier Rating.

## Balance targets
- Standard passenger-car delivery: about +25% baseline.
- Long-distance: about +30%.
- Urgent / high-value / demanding deliveries: about +35–40%.
- Progression bonus grows slowly and has a soft cap, while XP and level continue forever.

Re-check definitions after game/DLC updates.
