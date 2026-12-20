#!/usr/bin/env python3
"""Download Rhode Island's drivable-road candidates from OpenStreetMap as GeoJSON.

The output is source geography for processing, not an ATS map or a guarantee
that every feature is legal for trucks. Review access, vehicle, width and
height tags before generating the in-game road network.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
QUERY = r"""
[out:json][timeout:180];
area["name"="Rhode Island"]["boundary"="administrative"]["admin_level"="4"]->.state;
way(area.state)["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|road|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"];
out body geom;
"""

def convert(data: dict[str, Any]) -> dict[str, Any]:
    features = []
    skipped = 0
    for element in data.get("elements", []):
        if element.get("type") != "way":
            continue
        geometry = element.get("geometry") or []
        if len(geometry) < 2:
            skipped += 1
            continue
        coordinates = [[point["lon"], point["lat"]] for point in geometry]
        tags = element.get("tags", {})
        features.append({
            "type": "Feature",
            "id": f"osm-way-{element['id']}",
            "properties": {
                "osm_way_id": element["id"],
                "osm_node_ids": element.get("nodes", []),
                **tags,
            },
            "geometry": {"type": "LineString", "coordinates": coordinates},
        })
    return {
        "type": "FeatureCollection",
        "name": "Rhode Island OSM road candidates",
        "metadata": {
            "source": "OpenStreetMap contributors",
            "source_url": "https://www.openstreetmap.org/copyright",
            "license": "ODbL-1.0",
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "overpass_endpoint": OVERPASS_URL,
            "query": QUERY.strip(),
            "features_skipped_without_geometry": skipped,
            "note": "Road candidates only; inspect access and truck restrictions before use.",
        },
        "features": features,
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_roads.geojson"))
    parser.add_argument("--endpoint", default=OVERPASS_URL)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()
    if args.retries < 1 or args.retries > 8:
        parser.error("--retries must be between 1 and 8")

    request = urllib.request.Request(
        args.endpoint,
        data=urllib.parse.urlencode({"data": QUERY}).encode("utf-8"),
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "ATS-Earth-Rhode-Island/0.1 (OSM data preparation; contact via repository)",
        },
        method="POST",
    )
    payload = None
    for attempt in range(args.retries):
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                payload = json.loads(response.read().decode("utf-8"))
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            if attempt + 1 == args.retries:
                print(f"ERROR: Overpass request failed: {exc}", file=sys.stderr)
                return 2
            time.sleep(5 * (attempt + 1))

    result = convert(payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(result['features'])} road features to {args.output}")
    print("Source: OpenStreetMap contributors; data is ODbL-licensed.")
    print("This is not yet a playable ATS map. Check truck access and topology next.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
