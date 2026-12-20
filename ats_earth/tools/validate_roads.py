#!/usr/bin/env python3
"""Validate a GeoJSON road LineString collection and report endpoint components.

This checks source-data topology only. It does not compile an SCS map or prove
that roads are driveable in American Truck Simulator.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

def endpoint_key(point: list[float], precision: int) -> tuple[int, int]:
    lon, lat = point[:2]
    scale = 10 ** precision
    return round(lon * scale), round(lat * scale)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geojson", type=Path, help="GeoJSON FeatureCollection")
    parser.add_argument("--precision", type=int, default=5,
                        help="decimal places used to join endpoints (default: 5)")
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

    graph: dict[tuple[int, int], set[tuple[int, int]]] = defaultdict(set)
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
            if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
                bad = True
                break
            points.append([lon, lat])
        if bad:
            errors.append(f"feature {index}: invalid coordinate")
            continue
        keys = [endpoint_key(points[0], args.precision), endpoint_key(points[-1], args.precision)]
        graph[keys[0]].add(keys[1])
        graph[keys[1]].add(keys[0])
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
    print(f"Endpoint nodes: {len(graph)}")
    print(f"Connected components: {len(components)}")
    if components:
        print("Component sizes (largest first): " + ", ".join(map(str, sorted(components, reverse=True)[:20])))
    for error in errors:
        print("ERROR: " + error)
    if errors:
        return 1
    if len(components) > 1:
        print("WARNING: multiple components; inspect whether these are intentional.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
