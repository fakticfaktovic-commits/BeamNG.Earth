#!/usr/bin/env python3
"""Download named settlements and place points inside Rhode Island from OSM.

Includes city, town, village, hamlet, suburb, neighbourhood and isolated
dwelling place tags. Non-point OSM objects are represented by their Overpass
center point. This supplies labels/landmarks, not authoritative city limits.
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
area(3600392915)->.state;
(
  node(area.state)["place"~"^(city|town|village|hamlet|suburb|neighbourhood|isolated_dwelling)$"];
  way(area.state)["place"~"^(city|town|village|hamlet|suburb|neighbourhood|isolated_dwelling)$"];
  relation(area.state)["place"~"^(city|town|village|hamlet|suburb|neighbourhood|isolated_dwelling)$"];
);
out center tags;
"""


def convert(data: dict[str, Any]) -> dict[str, Any]:
    features = []
    skipped = 0
    for element in data.get("elements", []):
        tags = element.get("tags") or {}
        if element.get("type") == "node":
            lon, lat = element.get("lon"), element.get("lat")
        else:
            center = element.get("center") or {}
            lon, lat = center.get("lon"), center.get("lat")
        if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
            skipped += 1
            continue
        features.append({
            "type": "Feature",
            "id": f"osm-{element.get('type')}-{element.get('id')}",
            "properties": {
                "osm_type": element.get("type"),
                "osm_id": element.get("id"),
                **tags,
            },
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
        })
    return {
        "type": "FeatureCollection",
        "name": "Rhode Island OSM places",
        "metadata": {
            "source": "OpenStreetMap contributors",
            "source_url": "https://www.openstreetmap.org/copyright",
            "license": "ODbL-1.0",
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "overpass_endpoint": OVERPASS_URL,
            "query": QUERY.strip(),
            "features_skipped_without_center": skipped,
            "note": "Place labels and center points; not legal or administrative boundary polygons.",
        },
        "features": features,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_places.geojson"))
    parser.add_argument("--endpoint", default=OVERPASS_URL)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.retries <= 8:
        parser.error("--retries must be between 1 and 8")
    request = urllib.request.Request(
        args.endpoint,
        data=urllib.parse.urlencode({"data": QUERY}).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "User-Agent": "ATS-Earth-Rhode-Island/0.1 (OSM data preparation; repository contact)"},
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
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Wrote {len(result['features'])} place features to {args.output}")
    print("Source: OpenStreetMap contributors; data is ODbL-licensed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
