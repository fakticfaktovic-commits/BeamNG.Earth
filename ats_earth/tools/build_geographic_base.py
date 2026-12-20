#!/usr/bin/env python3
"""Merge OSM roads and places into one Rhode Island local-metric dataset.

This is an interchange/preparation format, not an SCS native map exporter.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from pyproj import Transformer

SOURCE_CRS = "EPSG:4326"
TARGET_CRS = "EPSG:32130"
ORIGIN_LON_LAT = (-71.4128, 41.8239)


def _load_collection(path: Path, label: str) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {label} input {path}: {exc}") from exc
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection":
        raise ValueError(f"{label} input must be a GeoJSON FeatureCollection")
    if not isinstance(data.get("features"), list):
        raise ValueError(f"{label} input has no feature list")
    return data


def _project_position(position: Any, transformer: Transformer, origin: tuple[float, float],
                      index: int, label: str) -> list[float]:
    if not isinstance(position, (list, tuple)) or len(position) < 2:
        raise ValueError(f"{label} feature {index} has an invalid coordinate")
    try:
        lon, lat = float(position[0]), float(position[1])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} feature {index} has a non-numeric coordinate") from exc
    if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError(f"{label} feature {index} has an out-of-range coordinate")
    x, y = transformer.transform(lon, lat)
    return [round(x - origin[0], 3), round(y - origin[1], 3)]


def build_dataset(roads: dict[str, Any], places: dict[str, Any]) -> dict[str, Any]:
    if roads.get("type") != "FeatureCollection" or not isinstance(roads.get("features"), list):
        raise ValueError("roads must be a GeoJSON FeatureCollection")
    if places.get("type") != "FeatureCollection" or not isinstance(places.get("features"), list):
        raise ValueError("places must be a GeoJSON FeatureCollection")

    transformer = Transformer.from_crs(SOURCE_CRS, TARGET_CRS, always_xy=True)
    ox, oy = transformer.transform(*ORIGIN_LON_LAT)
    origin = (ox, oy)
    output_features: list[dict[str, Any]] = []
    bounds = {"min_x": None, "min_y": None, "max_x": None, "max_y": None}

    def add(source: dict[str, Any], kind: str) -> None:
        for index, feature in enumerate(source["features"]):
            if not isinstance(feature, dict) or not isinstance(feature.get("geometry"), dict):
                raise ValueError(f"{kind} feature {index} has invalid structure")
            geometry = feature["geometry"]
            geometry_type = geometry.get("type")
            expected = "LineString" if kind == "road" else "Point"
            if geometry_type != expected:
                raise ValueError(f"{kind} feature {index} must be a {expected}")
            coords = geometry.get("coordinates")
            if kind == "road":
                if not isinstance(coords, list) or len(coords) < 2:
                    raise ValueError(f"road feature {index} needs at least two coordinates")
                projected = [_project_position(p, transformer, origin, index, kind) for p in coords]
            else:
                projected = _project_position(coords, transformer, origin, index, kind)

            positions = projected if kind == "road" else [projected]
            for x, y in positions:
                bounds["min_x"] = x if bounds["min_x"] is None else min(bounds["min_x"], x)
                bounds["min_y"] = y if bounds["min_y"] is None else min(bounds["min_y"], y)
                bounds["max_x"] = x if bounds["max_x"] is None else max(bounds["max_x"], x)
                bounds["max_y"] = y if bounds["max_y"] is None else max(bounds["max_y"], y)

            properties = dict(feature.get("properties") or {})
            properties["source_kind"] = kind
            properties["ats_earth_local_m"] = projected
            output_features.append({
                "type": "Feature",
                "id": feature.get("id"),
                "properties": properties,
                "geometry": geometry,
            })

    add(roads, "road")
    add(places, "place")
    metadata_sources = {
        "roads": roads.get("metadata", {}),
        "places": places.get("metadata", {}),
    }
    return {
        "type": "ATS_EARTH_RHODE_ISLAND_BASE",
        "version": 1,
        "projected_crs": TARGET_CRS,
        "source_crs": SOURCE_CRS,
        "coordinate_unit": "metre",
        "target_game_metres_per_real_metre": 1.0,
        "origin_lon_lat": list(ORIGIN_LON_LAT),
        "counts": {
            "roads": sum(1 for f in output_features if f["properties"]["source_kind"] == "road"),
            "places": sum(1 for f in output_features if f["properties"]["source_kind"] == "place"),
            "total": len(output_features),
        },
        "local_bounds_m": bounds,
        "source_metadata": metadata_sources,
        "attribution": "© OpenStreetMap contributors",
        "license": "ODbL-1.0",
        "features": output_features,
        "limitations": [
            "Preparation dataset only; not an SCS native map or playable ATS mod.",
            "Place points are labels/centers, not administrative boundary polygons.",
            "1:1 is a target scale and requires measurement in the SCS editor and in-game.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roads", type=Path, default=Path("data/rhode_island_roads.geojson"))
    parser.add_argument("--places", type=Path, default=Path("data/rhode_island_places.geojson"))
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_base_metric.json"))
    args = parser.parse_args()
    try:
        result = build_dataset(_load_collection(args.roads, "roads"),
                               _load_collection(args.places, "places"))
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot build combined base: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {result['counts']['total']} features ({result['counts']['roads']} roads, "
          f"{result['counts']['places']} places) to {args.output}")
    print(f"CRS: {TARGET_CRS}; local bounds: {result['local_bounds_m']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
