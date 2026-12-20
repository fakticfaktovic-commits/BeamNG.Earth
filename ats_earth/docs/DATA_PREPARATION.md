# Rhode Island data preparation

## Download the first road dataset

From the repository root:

```bash
python ats_earth/tools/download_osm_roads.py
python ats_earth/tools/validate_roads.py data/rhode_island_roads.geojson
```

The downloader requests motor-vehicle road classes in the Rhode Island administrative area from the public Overpass API and writes GeoJSON with OSM way IDs, node IDs, tags, retrieval timestamp and licence metadata. It uses Python's standard library only.

Do not commit a large generated extract by default. Keep generated data locally or publish it as a versioned release artifact after reviewing ODbL obligations and repository size. Keep attribution with all derived data.

## Important data limitations

- OSM highway classes identify road function, not guaranteed truck access.
- Inspect `access`, `vehicle`, `motor_vehicle`, `hgv`, `maxheight`, `maxweight`, `maxwidth`, `oneway`, `bridge`, `tunnel` and `layer` tags.
- This first downloader retains only motor-vehicle road classes and preserves tags; it does not yet resolve turn restrictions, split ways at all intersections, or generate SCS road items.
- Overpass may rate-limit or time out. Retry later rather than repeatedly querying.
- OpenStreetMap data is licensed under ODbL. Attribution and share-alike obligations must be respected.

## SCS editor validation path

SCS documents the built-in map editor and road construction workflow. The editor supports connected road items and road-node snapping; a generated road network must ultimately be represented in the native editor format and tested in-game. See the SCS [Map Editor documentation](https://modding.scssoft.com/wiki/Documentation/Tools/Map_Editor) and [Roads tutorial](https://modding.scssoft.com/wiki/Tutorials/Map_Editor/Roads).

The first game-side milestone is a small Providence-area test map, not an automated full-state import. Confirm world scale, editor limits, sector loading, road collisions and truck traversal before expanding.


## Fixed state boundary identifier

The downloader uses the OpenStreetMap Rhode Island state boundary relation 392915 (Overpass area ID 3600392915), rather than resolving the state by name at query time. This avoids ambiguity from duplicate or localized place names. OSM's Rhode Island boundary reference documents relation 392915 and identifies the state boundary as admin_level=4: https://wiki.openstreetmap.org/wiki/Rhode_Island.


## Road template selection work orders

After building the combined metric base, run:

```bash
python ats_earth/tools/build_road_profile_plan.py
```

This writes `data/rhode_island_road_profiles.json`. It groups OSM road classes into editor review categories (highway, arterial, collector, local street, service access) and carries explicit lane/width tags, one-way, surface, bridge, tunnel and layer tags. Missing widths or lane counts are left unknown and flagged for manual verification; the tool does not invent SCS road template names or default dimensions. The resulting work orders still need a human to choose an actual road look in the installed SCS editor and validate it in-game.


## Road topology and crossing audit

Run after building the metric base:

```bash
python ats_earth/tools/audit_road_topology.py
```

The report is written to `data/rhode_island_topology_audit.json`. It counts shared endpoint junctions and dangling endpoints, then checks planar intersections between road segments using a spatial grid. Same-grade un-noded crossings are highlighted for topology repair; crossings with differing OSM layer/bridge/tunnel tags are separated into a review category. These are candidates for editor inspection, not automatically connected junctions: grade tags may be incomplete, and a 2D crossing alone does not establish road connectivity.


## DEM-based road elevation profiles

The elevation sampler uses a locally supplied, georeferenced DEM GeoTIFF. Install the optional raster dependency (now included in the pipeline requirements), obtain a DEM whose licence permits your intended mod distribution, and verify its horizontal and vertical datums:

```bash
python ats_earth/tools/sample_road_elevations.py data/rhode_island_base_metric.json data/rhode_island_dem.tif --spacing 25
```

This writes `data/rhode_island_road_elevation.json` with 3D centreline samples in the same local metric coordinate frame. The sampler transforms coordinates into the DEM CRS and retains missing/nodata samples explicitly. The values are ground elevations, not bridge deck or tunnel floor heights; those structures need separate modelling. The DEM is not downloaded automatically, so no elevation coverage is claimed until a real DEM file is supplied.


## Downloading USGS elevation data

The project includes a downloader for USGS 3DEP products through the official TNM Access API. First inspect available 1-meter DEM products without downloading:

```bash
python ats_earth/tools/download_usgs_dem.py --resolution 1m --list-only
```

Download the listed tiles and mosaic them into the DEM expected by the road sampler:

```bash
python ats_earth/tools/download_usgs_dem.py --resolution 1m
python ats_earth/tools/sample_road_elevations.py data/rhode_island_base_metric.json data/rhode_island_dem.tif --spacing 25
```

If 1-meter DEM coverage is unavailable, query the coarser 1/3-arc-second product:

```bash
python ats_earth/tools/download_usgs_dem.py --resolution 1/3arcsec
```

The downloader stores a product manifest and retains the original GeoTIFF tiles. It only mosaics tiles returned by the API for the Rhode Island bounding box; API results may not cover every part of the state. Check the mosaic bounds, nodata areas, product dates and vertical datum before using elevations in-game. The USGS TNM Access API is documented at https://tnmaccess.nationalmap.gov/api/v1/docs and USGS identifies it as the programmatic access point for downloadable National Map products.


### Attach DEM elevations to editor handoff

After generating road elevation profiles, include them in the editor handoff manifest:

```bash
python ats_earth/tools/build_editor_handoff.py data/rhode_island_base_metric.json --elevation data/rhode_island_road_elevation.json --output data/rhode_island_editor_handoff.json
```

Profiles are joined by the original combined-dataset feature index and checked against the OSM way ID when available. The handoff records valid and missing sample counts and attaches 3D local vertices to each matching road. A profile referring to a missing/non-road feature or a mismatched OSM way ID is rejected. Without `--elevation`, the previous 2D handoff format remains unchanged. Attached z values are ground elevations only; bridge decks and tunnel floors still require manual engineering.


## DEM coverage by 4 km terrain sector

Once a DEM mosaic exists, calculate terrain coverage and elevation ranges for each sector:

```bash
python ats_earth/tools/build_terrain_sector_index.py data/rhode_island_sector_index.json data/rhode_island_dem.tif --spacing 100
```

The output `data/rhode_island_terrain_sector_coverage.json` reports sample coverage, missing samples, and minimum/maximum/mean ground elevation for each 4 km sector. The default 100 m sampling grid is an audit estimate, not a pixel-perfect coverage mask. Reduce `--spacing` for a denser audit. This output is metadata for terrain production planning; it does not generate heightmaps or native SCS sector files.


## Export per-sector terrain height rasters

After downloading/mosaicking the DEM and building the sector index, export one projected GeoTIFF per 4 km sector:

```bash
python ats_earth/tools/export_terrain_tiles.py data/rhode_island_sector_index.json data/rhode_island_dem.tif --output-dir data/terrain_tiles --resolution 5 --resampling bilinear
```

The default 5 m pixel size creates 800 × 800 float32 height rasters for 4 km sectors. Each tile uses the project's metric CRS and exact sector bounds, with a manifest recording bounds, resolution, nodata counts and elevation range. Use `--resolution 1` for 1 m pixels when source coverage and storage allow it. Supported resampling methods are nearest, bilinear and cubic. This produces georeferenced height rasters for terrain authoring, not proprietary SCS binary terrain sectors. No vertical datum conversion or bridge/tunnel/road-earthwork modelling is performed.
