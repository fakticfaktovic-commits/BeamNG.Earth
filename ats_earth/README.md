# ATS: Earth — Rhode Island

Experimental real-world 1:1 map project for American Truck Simulator.

## First region

Rhode Island, USA. The first milestone is a small, technically verifiable region rather than a promise to generate an entire state immediately.

## Design rules

- Target real-world scale: 1 game metre represents 1 real metre. This is a target to verify in the SCS editor and in-game, not yet a verified playable result.
- Road geometry and topology come from openly licensed geographic data (initially OpenStreetMap).
- Reuse compatible assets already installed with ATS by referencing the game's available prefabs/models/materials where the map format permits it. Do not copy proprietary game asset files into this repository or redistribute them.
- Preserve real road connectivity, junctions, bridges, ramps and access restrictions. Do not connect roads merely because they are geographically close.
- Use real dimensions where source data exists; validate road widths, lane count, clearances and object scale against in-game assets.
- Water, buildings, fenced areas and protected/private land are not driveable. The goal is a continuous, usable road network, not driveability through every parcel.

## Repository layout

- `data/`: source extracts and derived GeoJSON (source data must retain attribution and licence metadata).
- `tools/`: reproducible import and validation utilities.
- `scs/`: SCS map-editor project/export material, once a valid editor project is established.
- `docs/`: design notes and validation criteria.

## Current status

This branch establishes project scope and the first road-network validation utility. It is not yet a playable ATS map. A real SCS map-editor project, compatible game assets, terrain, prefabs and in-game testing are still required.

See [the implementation plan](../docs/ATS_EARTH_RHODE_ISLAND.md).
