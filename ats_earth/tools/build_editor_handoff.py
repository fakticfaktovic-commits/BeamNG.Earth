#!/usr/bin/env python3
"""Create an SCS-editor handoff manifest from the metric Rhode Island base."""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

def _point_key(point: list[float], node_id: Any = None) -> str:
    if node_id is not None:
        return f"osm-node:{node_id}"
    return f"xy:{point[0]:.3f},{point[1]:.3f}"

def build_manifest(dataset: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(dataset, dict) or dataset.get("type") != "ATS_EARTH_RHODE_ISLAND_BASE":
        raise ValueError("input must be an ATS_EARTH_RHODE_ISLAND_BASE dataset")
    features = dataset.get("features")
    if not isinstance(features, list):
        raise ValueError("dataset has no feature list")

    roads = []
    places = []
    node_roads: dict[str, set[int]] = defaultdict(set)
    node_positions: dict[str, list[float]] = {}
    total_length = 0.0

    for source_index, feature in enumerate(features):
        if not isinstance(feature, dict):
            raise ValueError(f"feature {source_index} is invalid")
        props = feature.get("properties") or {}
        coords = props.get("ats_earth_local_m")
        if props.get("source_kind") == "place":
            if not isinstance(coords, list) or len(coords) < 2:
                raise ValueError(f"place feature {source_index} has invalid projected point")
            places.append({
                "source_feature_index": source_index,
                "name": props.get("name"),
                "place_type": props.get("place"),
                "osm_type": props.get("osm_type"),
                "osm_id": props.get("osm_id"),
                "position_local_m": coords,
            })
            continue
        if props.get("source_kind") != "road":
            continue
        if not isinstance(coords, list) or len(coords) < 2:
            raise ValueError(f"road feature {source_index} has invalid projected line")
        if any(not isinstance(p, list) or len(p) < 2 or
               not all(isinstance(v, (int, float)) and math.isfinite(v) for v in p[:2])
               for p in coords):
            raise ValueError(f"road feature {source_index} has invalid projected vertices")

        node_ids = props.get("osm_node_ids") or []
        start_id = node_ids[0] if len(node_ids) == len(coords) else None
        end_id = node_ids[-1] if len(node_ids) == len(coords) else None
        start = [round(float(coords[0][0]), 3), round(float(coords[0][1]), 3)]
        end = [round(float(coords[-1][0]), 3), round(float(coords[-1][1]), 3)]
        start_key, end_key = _point_key(start, start_id), _point_key(end, end_id)
        length = sum(math.hypot(float(b[0])-float(a[0]), float(b[1])-float(a[1]))
                     for a, b in zip(coords, coords[1:]))
        if not math.isfinite(length):
            raise ValueError(f"road feature {source_index} has invalid length")
        record = {
            "road_index": len(roads),
            "source_feature_index": source_index,
            "osm_way_id": props.get("osm_way_id"),
            "name": props.get("name"),
            "highway": props.get("highway"),
            "ref": props.get("ref"),
            "oneway": props.get("oneway"),
            "maxspeed": props.get("maxspeed"),
            "access": {key: props[key] for key in
                       ("access", "vehicle", "motor_vehicle", "hgv", "goods", "truck",
                        "maxheight", "maxweight", "maxwidth", "maxlength") if key in props},
            "start_node_key": start_key,
            "end_node_key": end_key,
            "start_local_m": start,
            "end_local_m": end,
            "length_m": round(length, 3),
            "vertices_local_m": coords,
        }
        roads.append(record)
        total_length += length
        for key, point in ((start_key, start), (end_key, end)):
            node_roads[key].add(record["road_index"])
            node_positions.setdefault(key, point)

    junctions = []
    for key, indices in sorted(node_roads.items()):
        if len(indices) > 1:
            junctions.append({
                "node_key": key,
                "position_local_m": node_positions[key],
                "road_indices": sorted(indices),
                "degree": len(indices),
            })

    return {
        "type": "ATS_EARTH_SCS_EDITOR_HANDOFF",
        "version": 1,
        "projected_crs": dataset.get("projected_crs"),
        "coordinate_unit": "metre",
        "target_scale": "1 game metre per 1 real metre (unverified)",
        "summary": {
            "road_count": len(roads),
            "place_count": len(places),
            "junction_count": len(junctions),
            "road_network_length_m": round(total_length, 3),
        },
        "roads": roads,
        "places": places,
        "junctions": junctions,
        "limitations": [
            "This is an editor handoff manifest, not native SCS map data.",
            "Only shared OSM endpoint node IDs or matching endpoints are treated as junctions; interior crossings need explicit OSM topology or manual review.",
            "Road centerlines do not encode lane widths, elevation, banking, intersections, or SCS road templates.",
            "Access restrictions are carried through for review; they are not automatically interpreted as permission to drive.",
        ],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path,
                        default=Path("data/rhode_island_base_metric.json"))
    parser.add_argument("--output", type=Path,
                        default=Path("data/rhode_island_editor_handoff.json"))
    args = parser.parse_args()
    try:
        dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
        result = build_manifest(dataset)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot build editor handoff: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"Wrote {result['summary']['road_count']} roads, "
          f"{result['summary']['junction_count']} junctions and "
          f"{result['summary']['place_count']} places to {args.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
