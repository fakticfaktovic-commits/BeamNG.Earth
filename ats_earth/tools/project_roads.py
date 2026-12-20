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

def project_collection(source: dict[str, Any]) -> dict[str, Any]:
    try:
        output = project_collection(source)
    except (ValueError, TypeError) as exc:
        print(f"ERROR: cannot project road data: {exc}", file=sys.stderr)
        return 2

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Projected {converted} road features to local metric coordinates: {args.output}")
    print(f"CRS: {TARGET_CRS}; origin: Providence; units: metres.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
