#!/usr/bin/env python3
"""Validate a GeoJSON road LineString collection and report graph components.

Uses OSM node IDs when available, so shared intermediate junction nodes connect
roads correctly. Coordinate endpoints are a fallback for other GeoJSON input.
This checks source-data topology only; it does not compile an SCS map or prove
that roads are driveable in American Truck Simulator.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Hashable

Node = Hashable

def coordinate_key(point: list[float], precision: int) -> tuple[str, int, int]:
    scale = 10 ** precision
    return ("coord", round(point[0] * scale), round(point[1] * scale))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path, help="GeoJSON FeatureCollection")
    parser.add_argument("--precision", type=int, default=5,
                        help="decimal places for coordinate fallback (default: 5)")
    args = parser.parse_args()
    if not 0 <= args.precision <= 8:
        parser.error("--precision must be between 0 and 8")

    try:
        data: dict[str, Any] = json.loads(args.geojson.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read GeoJSON: {exc}", file=sys.stderr)
        return 2
    if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
        print("ERROR: expected a GeoJSON FeatureCollection", file=sys.stderr)
        return 2

    graph: dict[Node, set[Node]] = defaultdict(set)
    valid = 0
    errors: list[str] = []
    for index, feature in enumerate(data["features"]):
        geometry = (feature or {}).get("geometry") or {}
        coords = geometry.get("coordinates")
        if geometry.get("type") != "LineString" or not isinstance(coords, list) or len(coords) < 2:
            errors.append(f"feature {index}: expected LineString with at least two coordinates")
            continue
        points: list[list[float]] = []
        bad = False
        for point in coords:
            if not isinstance(point, list) or len(point) < 2:
                bad = True
                break
            try:
                lon, lat = float(point[0]), float(point[1])
            except (TypeError, ValueError):
                bad = True
                break
            if not (math.isfinite(lon) and math.isfinite(lat)
                    and -180 <= lon <= 180 and -90 <= lat <= 90):
                bad = True
                break
            points.append([lon, lat])
        if bad:
            errors.append(f"feature {index}: invalid coordinate")
            continue

        properties = (feature or {}).get("properties") or {}
        osm_ids = properties.get("osm_node_ids")
        if isinstance(osm_ids, list) and len(osm_ids) == len(points) and all(
            isinstance(node_id, int) for node_id in osm_ids
        ):
            keys: list[Node] = [("osm", node_id) for node_id in osm_ids]
        else:
            keys = [coordinate_key(point, args.precision) for point in points]

        for left, right in zip(keys, keys[1:]):
            if left != right:
                graph[left].add(right)
                graph[right].add(left)
        valid += 1

    unseen = set(graph)
    components: list[int] = []
    while unseen:
        start = unseen.pop()
        queue = deque([start])
        size = 1
        while queue:
            node = queue.popleft()
            for neighbour in graph[node]:
                if neighbour in unseen:
                    unseen.remove(neighbour)
                    queue.append(neighbour)
                    size += 1
        components.append(size)

    print(f"Valid road features: {valid}")
    print(f"Road graph nodes: {len(graph)}")
    print(f"Connected components: {len(components)}")
    if components:
        print("Component sizes (largest first): "
              + ", ".join(map(str, sorted(components, reverse=True)[:20])))
    for error in errors:
        print("ERROR: " + error)
    if errors:
        return 1
    if len(components) > 1:
        print("WARNING: multiple components; inspect whether these are intentional.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
