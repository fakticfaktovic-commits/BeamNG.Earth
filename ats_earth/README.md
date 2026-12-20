# ATS: Earth data pipeline

Run from the repository root:

```bash
python -m pip install -r ats_earth/requirements.txt
python ats_earth/tools/download_osm_roads.py\npython ats_earth/tools/download_osm_places.py
python ats_earth/tools/validate_roads.py data/rhode_island_roads.geojson
python ats_earth/tools/project_roads.py data/rhode_island_roads.geojson\npython ats_earth/tools/audit_truck_access.py data/rhode_island_roads.geojson --output data/rhode_island_truck_audit.json
```

The road downloader fetches OSM drivable-road candidates; the places downloader fetches named settlements and place centers; the validator checks the source road graph; the projector creates local metric coordinates using EPSG:32130 and a Providence-area origin. Source longitude/latitude is retained. Generated data is ignored by git.

EPSG:32130 is NAD83 / Rhode Island State Plane with metre units. This gives a consistent local coordinate system; it does not by itself prove ATS will display the world at 1:1. That must be checked against known distances in the SCS editor and in-game.

SCS documents the map editor's 4 km × 4 km sectors and connected road items/nodes. Native map files must be created and saved by the editor; this pipeline does not fabricate the editor's binary sector files.
\n\nThe truck-access audit groups road classes and identifies OSM access restrictions and vehicle dimension/weight limit tags for manual review. It does not silently remove roads: conditional and incomplete OSM access data must be checked against authoritative truck rules before routing.\n