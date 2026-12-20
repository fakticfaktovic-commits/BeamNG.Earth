# ATS: Earth — Rhode Island implementation plan

## Goal

Create a real-world-scale Rhode Island map for American Truck Simulator, using real road alignments and geography while building the result in the formats and constraints supported by the SCS map editor and game engine.

## Scope of the first prototype

1. Obtain a small OpenStreetMap extract covering Rhode Island and a narrow border buffer. Keep the OSM attribution and ODbL obligations with every derived dataset.
2. Classify drivable public roads, ramps, service roads and private/access-restricted ways. Keep pedestrian paths and non-drivable features out of the truck network.
3. Preserve road topology: junctions, bridges, tunnels, one-way direction, turn restrictions and grade separation. Never create a junction just because two lines cross in 2D.
4. Convert geographic coordinates to a projected metric coordinate system and define an explicit 1:1 world-coordinate transform. Confirm the transform against known distances in the SCS editor.
5. Build a small pilot around Providence before attempting the entire state. Validate road width, lane geometry, intersections, collision, terrain and loading performance.
6. Reuse base-game ATS assets by reference where supported and compatible. Inspect the installed game's asset catalogue/editor availability first. Do not bundle extracted proprietary SCS models, textures or sounds in this repository.
7. Expand to the rest of Rhode Island only after the pilot passes in-game tests.

## Asset and scale policy

- Prefer existing ATS models/prefabs for common buildings, street furniture, vegetation, signs and road infrastructure when they are suitable.
- Match asset dimensions to measured real-world footprints; do not stretch a model arbitrarily to force a fit.
- Where no suitable asset exists, record the gap and create a legally distributable custom asset or use a neutral placeholder.
- 1:1 is a project target, not a guarantee that every SCS editor subsystem or ATS map convention supports a state-sized 1:1 map. Test editor coordinate limits, sector loading, map boundaries, performance and game navigation before committing to the full-state layout.
- A continuous road graph is required. Private driveways and non-public land are not automatically included; water crossings require real bridges or ferry links.

## Data pipeline

Source: OpenStreetMap extracts and suitable public elevation data. Keep source URLs, retrieval date, attribution and licence in metadata.

Pipeline stages:
- extract and filter road features;
- project coordinates into metres;
- preserve topology and tags;
- validate geometry and connected components;
- simplify geometry only within a documented tolerance;
- generate SCS-editor-compatible road geometry and nodes;
- add terrain, intersections, signs, prefabs and collision;
- package and test in ATS.

The repository validator currently checks GeoJSON line geometry and endpoint connectivity. It is a data-quality gate, not an SCS map compiler.

## Acceptance criteria for the pilot

- All included road features have valid LineString geometry and finite coordinates.
- Road endpoint graph has no unexpected disconnected components; intentional islands/isolated service areas are explicitly documented.
- No false junctions are introduced at bridges, tunnels or grade-separated crossings.
- Test routes can be driven end-to-end in ATS without broken road links, missing collision or impassable joins.
- Known measured distances in the editor match the intended 1:1 transform within a documented tolerance.
- Reused base-game assets resolve on a clean installation with the required game/DLC dependencies documented.
- No proprietary game asset files are committed.

## Current limitations

No playable map is included yet. A genuine SCS editor project and in-game validation are mandatory before describing the result as playable. The game editor's coordinate, sector and performance limits must be established experimentally.
