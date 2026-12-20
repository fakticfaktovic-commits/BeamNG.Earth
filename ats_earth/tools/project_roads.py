#!/usr/bin/env python3
"""Project Rhode Island OSM road coordinates into local metric coordinates.

Source longitude/latitude is retained. The output is a JSON wrapper, not
GeoJSON and not an SCS native map/sector exporter.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from pyproj import Transformer

SOURCE_CRS = "EPSG:4326"
TARGET_CRS = "EPSG:32130"
ORIGIN_LON_LAT = (-71.4128, 41.8239)  # Providence-area local origin


def project_collection(source: dict[str, Any]) -> dict[str, Any]:
    if source.get("type") != "FeatureCollection" or not isinstance(source.get("features"), list):
        raise ValueError("expected a GeoJSON FeatureCollection")
    transformer = Transformer.from_crs(SOURCE_CRS, TARGET_CRS, always_xy=True)
    origin_x, origin_y = transformer.transform(*ORIGIN_LON_LAT)
    output = {
        "type": "ATS_EARTH_METRIC_ROADS",
        "source_metadata": source.get("metadata", {}),
        "projected_crs": TARGET_CRS,
        "coordinate_unit": "metre",
        "target_game_metres_per_real_metre": 1.0,
        "origin_lon_lat": list(ORIGIN_LON_LAT),
        "features": [],
    }
    for index, feature in enumerate(source["features"]):
        if not isinstance(feature, dict):
            raise ValueError(f"feature {index} is not an object")
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates")
        if geometry.get("type") != "LineString" or not isinstance(coords, list) or len(coords) < 2:
            raise ValueError(f"feature {index} must be a LineString with at least two coordinates")
        projected = []
        for point in coords:
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                raise ValueError(f"feature {index} contains an invalid coordinate")
            x, y = transformer.transform(float(point[0]), float(point[1]))
            projected.append([round(x - origin_x, 3), round(y - origin_y, 3)])
        properties = dict(feature.get("properties") or {})
        properties["ats_earth_local_m"] = projected
        output["features"].append({
            "type": "Feature",
            "properties": properties,
            "geometry": geometry,
        })
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path, help="input OSM road GeoJSON")
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_roads_metric.json"))
    args = parser.parse_args()
    try:
        source = json.loads(args.geojson.read_text(encoding="utf-8"))
        output = project_collection(source)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot project road data: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Projected {len(output['features'])} road features: {args.output}")
    print(f"CRS: {TARGET_CRS}; origin: Providence-area; units: metres.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
