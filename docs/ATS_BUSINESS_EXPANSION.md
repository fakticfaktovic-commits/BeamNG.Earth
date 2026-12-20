# ATS: American Business Expansion — project plan

Last updated: 2026-12-21

## Repository

- Repository: `fakticfaktovic-commits/BeamNG.Earth`
- Working branch: `feature/ats-business-manager`
- All ATS-specific work lives under `ats_business/`.
- Do not alter BeamNG.Earth runtime or its existing mod.
- Branch was created from `feature/desktop-region-launcher` at `eb3c40d32555a3d70aa62ee5f9f1a1afeb577386`.

## Product direction

Build **ATS: American Business Expansion**, a native ATS economy/freight mod with a small-carrier business theme.

### Native mod features for first release

1. Additional freight cargoes, with realistic body types, weights, reward-per-kilometre, loading times, fragility, and job probability.
2. Company cargo acceptance/production definitions, only where the game supports attaching them to existing depot prefabs.
3. An optional economy/banking tuning profile after extracting and checking the target ATS version's actual `economy_data.sii` and `bank_data.sii`.
4. A standard `.scs` archive, manifest, install notes, and compatibility checks.

### Technical reality / limits

SCS definition files support cargo definitions, company depot definitions, and economy/bank tuning. Cargoes are defined under `def/cargo/` and included through an infixed `def/cargo.<mod>.sii` storage file. Cargoes need compatible trailer hookup definitions to appear on suitable trailers. Company depots are not just a name in a list: they need company storage inclusion and city/prefab editor definitions. Therefore, do not add fictional depots without valid map prefab references.

Native definition mods do not provide a general-purpose player-owned-company management UI, dynamic share market, or custom driver-management screens. If those become a goal, build a separate companion tool rather than claiming the SII mod can do it.

## Research references

- SCS Modding Wiki — [Game data and definition layout](https://modding.scssoft.com/wiki/Documentation/Engine/Game_data): identifies the infixed storage files for cargoes and companies, and the economy/bank definition files. The page itself warns that its broad folder overview may be obsolete, so verify against current game archives.
- SCS Modding Wiki — [cargo_data](https://modding.scssoft.com/wiki/Documentation/Engine/Units/cargo_data): cargo name, body types, volume, mass, reward per km, load time, fragility, valuable/overweight/ADR flags, distance bounds, probability, and cargo groups.
- SCS Modding Wiki — [cargo_def](https://modding.scssoft.com/wiki/Documentation/Engine/Units/cargo_def): company input/output links to cargo definitions.
- SCS Modding Wiki — [company_permanent](https://modding.scssoft.com/wiki/Documentation/Engine/Units/company_permanent): company display name and generated cargo/depot associations.

## Implementation checklist

- [ ] Inspect current ATS version and extract the matching `def.scs` definitions.
- [ ] Confirm the current syntax and include conventions for cargo, company, economy, and bank files.
- [ ] Choose a coherent first cargo set and check compatible trailer cargo hookups.
- [ ] Add unique namespaced SII units and infixed storage files.
- [ ] Add an optional economy profile only after verifying all attributes against current game files.
- [ ] Build the `.scs` archive with a valid manifest.
- [ ] Run static checks for duplicate unit IDs, missing includes, missing cargo references, and missing trailer hookups.
- [ ] Test in ATS with a clean profile and inspect the game log for SII errors.
- [ ] Record tested ATS version and known limitations here.

## User workflow

The user wants work done directly in this GitHub repository and prefers concise updates over progress narration. Keep the project plan updated after meaningful implementation and testing. Do not ask the user to run Git commands.
