#!/usr/bin/env python3
"""Create road-profile work orders without inventing unknown road dimensions."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PROFILE_BY_HIGHWAY = {
    "motorway": "controlled_access_highway",
    "motorway_link": "highway_ramp",
    "trunk": "major_highway",
    "trunk_link": "highway_ramp",
    "primary": "major_arterial",
    "primary_link": "arterial_connector",
    "secondary": "secondary_arterial",
    "secondary_link": "arterial_connector",
    "tertiary": "collector",
    "tertiary_link": "collector_connector",
    "unclassified": "local_road",
    "residential": "local_street",
    "living_street": "traffic_calmed_street",
    "service": "service_access",
    "road": "unclassified_review",
}
NON_TRUCK_CLASSES = {"footway", "cycleway", "path", "pedestrian", "steps", "bridleway"}

def _positive_number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
    elif isinstance(value, str):
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(m|metres?|meters?)?\s*", value, re.I)
        if not match:
            return None
        number = float(match.group(1))
    else:
        return None
    return number if math.isfinite(number) and number > 0 else None

def _positive_int(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"\s*\d+\s*", value):
        number = int(value)
        return number if number > 0 else None
    return None

def build_profile_plan(dataset: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(dataset, dict) or dataset.get("type") != "ATS_EARTH_RHODE_ISLAND_BASE":
        raise ValueError("input must be an ATS_EARTH_RHODE_ISLAND_BASE dataset")
    features = dataset.get("features")
    if not isinstance(features, list):
        raise ValueError("dataset has no feature list")

    work_orders = []
    counts: Counter[str] = Counter()
    for source_index, feature in enumerate(features):
        if not isinstance(feature, dict):
            raise ValueError(f"feature {source_index} is invalid")
        props = feature.get("properties") or {}
        if props.get("source_kind") != "road":
            continue
        highway = props.get("highway")
        if not isinstance(highway, str):
            highway = "unknown"
        profile = PROFILE_BY_HIGHWAY.get(highway, "manual_classification_required")
        lanes = _positive_int(props.get("lanes"))
        width_m = _positive_number(props.get("width"))
        if width_m is None:
            width_m = _positive_number(props.get("est_width"))
        review = []
        if profile == "manual_classification_required" or profile == "unclassified_review":
            review.append("select closest SCS road look/template after inspecting the in-game editor")
        if lanes is None:
            review.append("lane count is not tagged; verify from imagery or authoritative road data")
        if width_m is None:
            review.append("road width is not tagged; measure/select an SCS road template, do not infer from class alone")
        if props.get("access") in ("no", "private") or props.get("motor_vehicle") in ("no", "private"):
            review.append("restricted access tag: exclude from public truck route until reviewed")
        if highway in NON_TRUCK_CLASSES:
            review.append("non-motorized road class: do not build as a truck-drivable road")
        if props.get("bridge") == "yes":
            review.append("bridge structure: elevation and approach geometry require manual SCS editor work")
        if props.get("tunnel") == "yes":
            review.append("tunnel structure: underground layer and portal geometry require manual SCS editor work")
        if props.get("layer") is not None:
            review.append("non-default OSM layer: verify vertical separation and crossing behavior")
        counts[profile] += 1
        work_orders.append({
            "source_feature_index": source_index,
            "osm_way_id": props.get("osm_way_id"),
            "name": props.get("name"),
            "highway": highway,
            "editor_profile_group": profile,
            "lanes_tagged": lanes,
            "width_m_tagged": width_m,
            "oneway": props.get("oneway"),
            "surface": props.get("surface"),
            "bridge": props.get("bridge"),
            "tunnel": props.get("tunnel"),
            "layer": props.get("layer"),
            "review_required": review,
            "status": "needs_editor_template_selection",
        })
    return {
        "type": "ATS_EARTH_ROAD_PROFILE_WORK_ORDERS",
        "version": 1,
        "projected_crs": dataset.get("projected_crs"),
        "summary": {
            "road_count": len(work_orders),
            "profile_group_counts": dict(sorted(counts.items())),
            "roads_with_tagged_width": sum(x["width_m_tagged"] is not None for x in work_orders),
            "roads_with_tagged_lanes": sum(x["lanes_tagged"] is not None for x in work_orders),
            "roads_requiring_review": sum(bool(x["review_required"]) for x in work_orders),
        },
        "work_orders": work_orders,
        "policy": [
            "Profile groups are organization hints, not exact SCS road-look asset names.",
            "Only explicit OSM width/est_width and lanes tags are treated as dimensions.",
            "No default lane width or road width is fabricated from highway class.",
            "All roads require selection and validation against available SCS editor road templates.",
        ],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path, default=Path("data/rhode_island_base_metric.json"))
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_road_profiles.json"))
    args = parser.parse_args()
    try:
        dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
        result = build_profile_plan(dataset)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot build road profile plan: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {result['summary']['road_count']} road profile work orders to {args.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
