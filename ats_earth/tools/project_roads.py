#!/usr/bin/env python3
"""Add Rhode Island State Plane metric coordinates to OSM road GeoJSON.

The source lon/lat coordinates are preserved. Each feature receives a parallel
ats_earth_local_m coordinate array, transformed with EPSG:32130 (NAD83 /
Rhode Island, metres) and shifted so Providence City Hall is the local origin.
Requires pyproj; this is a geometry-preparation step, not an SCS map exporter.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SOURCE_CRS = "EPSG:4326"
TARGET_CRS = "EPSG:32130"
ORIGIN_LON_LAT = (-71.4128, 41.8239)  # Providence City Hall vicinity

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_roads_metric.json"))
    args = parser.parse_args()
    try:
        from pyproj import Transformer
    except ImportError:
        print("ERROR: install dependencies with: python -m pip install -r ats_earth/requirements.txt",
              file=sys.stderr)
        return 2
    try:
        source: dict[str, Any] = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read source GeoJSON: {exc}", file=sys.stderr)
        return 2
    if source.get("type") != "FeatureCollection" or not isinstance(source.get("features"), list):
        print("ERROR: expected a GeoJSON FeatureCollection", file=sys.stderr)
        return 2

    transformer = Transformer.from_crs(SOURCE_CRS, TARGET_CRS, always_xy=True)
    origin_x, origin_y = transformer.transform(*ORIGIN_LON_LAT)
    converted = 0
    for index, feature in enumerate(source["features"]):
        geometry = (feature or {}).get("geometry") or {}
        if geometry.get("type") != "LineString":
            continue
        coords = geometry.get("coordinates") or []
        if len(coords) < 2:
            continue
        local = []
        for point in coords:
            if not isinstance(point, list) or len(point) < 2:
                raise ValueError(f"feature {index}: malformed coordinate")
            x, y = transformer.transform(float(point[0]), float(point[1]))
            local.append([round(x - origin_x, 3), round(y - origin_y, 3)])
        feature.setdefault("properties", {})["ats_earth_local_m"] = local
        converted += 1

    output = {
        "format": "ats-earth-metric-road-source",
        "source_crs": SOURCE_CRS,
        "projected_crs": TARGET_CRS,
        "coordinate_unit": "metre",
        "scale_target": "1 game metre per 1 real-world metre",
        "local_origin": {
            "name": "Providence City Hall vicinity",
            "longitude": ORIGIN_LON_LAT[0],
            "latitude": ORIGIN_LON_LAT[1],
            "projected_crs": TARGET_CRS,
        },
        "source_metadata": source.get("metadata", {}),
        "features": source["features"],
        "converted_feature_count": converted,
        "warning": "Not an SCS map export. Confirm map-editor scale, sector placement, road templates and collision in ATS.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Projected {converted} road features to local metric coordinates: {args.output}")
    print(f"CRS: {TARGET_CRS}; origin: Providence; units: metres.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
