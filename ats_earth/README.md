# ATS: Earth data pipeline

Run from the repository root:

```bash
python -m pip install -r ats_earth/requirements.txt
python ats_earth/tools/download_osm_roads.py
python ats_earth/tools/download_osm_places.py
python ats_earth/tools/validate_roads.py data/rhode_island_roads.geojson
python ats_earth/tools/project_roads.py data/rhode_island_roads.geojson
python ats_earth/tools/audit_truck_access.py data/rhode_island_roads.geojson --output data/rhode_island_truck_audit.json
python ats_earth/tools/build_geographic_base.py
```

The road downloader fetches OSM drivable-road candidates; the places downloader fetches named settlements and place centers; the validator checks the source road graph; the projector creates local metric road coordinates; and the combined-base builder merges roads and places in one local coordinate frame. The truck-access audit reports access restrictions and vehicle dimension/weight limits for manual review.

The combined output is `data/rhode_island_base_metric.json`. It includes road and place features, original OSM tags and longitude/latitude geometry, local metric coordinates, counts, local bounds, and source attribution. Both layers use EPSG:32130 (NAD83 / Rhode Island State Plane), metre units, and the same Providence-area origin (-71.4128, 41.8239).

Generated data is ignored by git. OSM data is © OpenStreetMap contributors and licensed under ODbL-1.0; retain attribution and comply with the share-alike terms when distributing derived databases.

The 1:1 value is a target scale, not a verified property of the game. It must be checked against known distances in the SCS editor and in-game. SCS map sectors are 4 km × 4 km, and roads in the native map are editor-created road items connected through road nodes. This pipeline does not fabricate native SCS binary sector files and does not yet produce a playable ATS map.

Place points represent labels/centers, not authoritative administrative boundary polygons. Road candidates must still be checked for truck access, topology, and actual drivable suitability. Buildings, water, parks, and private/fenced land are not converted into drivable roads.
