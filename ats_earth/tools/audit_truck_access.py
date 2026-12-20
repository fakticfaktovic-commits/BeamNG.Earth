#!/usr/bin/env python3
"""Create a truck-access and road-class audit for an OSM road FeatureCollection.

This is an advisory data audit: OSM access tags can be incomplete or conditional.
It does not replace legal route validation or ATS in-game testing.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

RESTRICTED = {"no", "private", "agricultural", "forestry", "delivery", "customers"}
TRUCK_KEYS = ("hgv", "goods", "truck")
ACCESS_KEYS = ("motor_vehicle", "vehicle", "access")
RELEVANT_TAGS = (
    "access", "vehicle", "motor_vehicle", "hgv", "goods", "truck",
    "maxheight", "maxweight", "maxwidth", "maxlength", "oneway",
    "bridge", "tunnel", "layer", "lanes", "width", "surface",
    "name", "ref", "junction", "maxspeed",
)


def audit(collection: dict[str, Any]) -> dict[str, Any]:
    if collection.get("type") != "FeatureCollection" or not isinstance(collection.get("features"), list):
        raise ValueError("expected a GeoJSON FeatureCollection")
    classes: Counter[str] = Counter()
    access_values: Counter[str] = Counter()
    flags: Counter[str] = Counter()
    records = []
    for feature in collection["features"]:
        props = feature.get("properties") or {}
        highway = str(props.get("highway", "unknown"))
        classes[highway] += 1
        tags = {key: props[key] for key in RELEVANT_TAGS if key in props}
        for key in (*ACCESS_KEYS, *TRUCK_KEYS):
            if key in props:
                access_values[f"{key}={props[key]}"] += 1
        reasons = []
        for key in (*ACCESS_KEYS, *TRUCK_KEYS):
            value = str(props.get(key, "")).lower()
            if value in RESTRICTED:
                reasons.append(f"{key}={value}")
        if any(key in props for key in ("maxheight", "maxweight", "maxwidth", "maxlength")):
            reasons.append("vehicle-dimension-or-weight-limit-tagged")
        if "conditional" in props:
            reasons.append("conditional-access-tagged")
        if reasons:
            flags[";".join(reasons)] += 1
            records.append({
                "osm_way_id": props.get("osm_way_id"),
                "name": props.get("name"),
                "highway": highway,
                "review_flags": reasons,
                "tags": tags,
            })
    return {
        "summary": {
            "road_features": len(collection["features"]),
            "highway_classes": dict(sorted(classes.items())),
            "access_tag_values": dict(sorted(access_values.items())),
            "review_flag_groups": dict(sorted(flags.items())),
            "flagged_feature_count": len(records),
        },
        "review_required": records,
        "notice": "Flags are not an authoritative routing decision; inspect OSM tags and local truck regulations.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path)
    parser.add_argument("--output", type=Path, help="write JSON audit (default: print to stdout)")
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.geojson.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.exit(2, f"ERROR: {exc}\\n")
    rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
