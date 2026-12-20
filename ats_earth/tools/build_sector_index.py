#!/usr/bin/env python3
"""Build a 4 km SCS-sector planning index from the combined metric dataset.

The index is advisory only. It does not create native SCS sector files and
references source feature indices rather than duplicating full geometries.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SECTOR_SIZE_M = 4000


def build_index(dataset: dict[str, Any], sector_size_m: int = SECTOR_SIZE_M) -> dict[str, Any]:
    if not isinstance(dataset, dict) or dataset.get("type") != "ATS_EARTH_RHODE_ISLAND_BASE":
        raise ValueError("input must be an ATS_EARTH_RHODE_ISLAND_BASE dataset")
    if not isinstance(sector_size_m, int) or sector_size_m <= 0:
        raise ValueError("sector size must be a positive integer number of metres")
    features = dataset.get("features")
    if not isinstance(features, list):
        raise ValueError("dataset has no feature list")

    sectors: dict[tuple[int, int], dict[str, list[int]]] = {}
    for index, feature in enumerate(features):
        props = feature.get("properties") if isinstance(feature, dict) else None
        coords = props.get("ats_earth_local_m") if isinstance(props, dict) else None
        if not isinstance(coords, list) or not coords:
            raise ValueError(f"feature {index} has no projected coordinates")
        points = [coords] if len(coords) == 2 and all(isinstance(v, (int, float)) for v in coords) else coords
        if not points or any(not isinstance(p, (list, tuple)) or len(p) < 2 for p in points):
            raise ValueError(f"feature {index} has invalid projected coordinates")
        try:
            xs = [float(p[0]) for p in points]
            ys = [float(p[1]) for p in points]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"feature {index} has non-numeric projected coordinates") from exc
        if any(not math.isfinite(v) for v in xs + ys):
            raise ValueError(f"feature {index} has non-finite projected coordinates")

        min_col, max_col = math.floor(min(xs) / sector_size_m), math.floor(max(xs) / sector_size_m)
        min_row, max_row = math.floor(min(ys) / sector_size_m), math.floor(max(ys) / sector_size_m)
        kind = props.get("source_kind", "unknown")
        for row in range(min_row, max_row + 1):
            for col in range(min_col, max_col + 1):
                bucket = sectors.setdefault((col, row), {"roads": [], "places": [], "other": []})
                key = kind if kind in ("roads", "places") else ("roads" if kind == "road" else "other")
                bucket[key].append(index)

    entries = []
    for (col, row), content in sorted(sectors.items(), key=lambda item: (item[0][1], item[0][0])):
        entries.append({
            "sector_id": f"{col}_{row}",
            "column": col,
            "row": row,
            "bounds_local_m": {
                "min_x": col * sector_size_m,
                "min_y": row * sector_size_m,
                "max_x": (col + 1) * sector_size_m,
                "max_y": (row + 1) * sector_size_m,
            },
            "feature_indices": content,
            "counts": {key: len(value) for key, value in content.items()},
        })
    return {
        "type": "ATS_EARTH_SECTOR_PLANNING_INDEX",
        "version": 1,
        "sector_size_m": sector_size_m,
        "grid_origin_local_m": [0, 0],
        "projected_crs": dataset.get("projected_crs"),
        "source_dataset": "rhode_island_base_metric.json",
        "sector_count": len(entries),
        "sectors": entries,
        "limitations": [
            "A feature is assigned to every sector touched by its projected bounding box; this may over-assign long or diagonal roads.",
            "Feature indices refer to the source dataset features array.",
            "This index is not a native SCS sector export and does not prove in-game connectivity.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path, default=Path("data/rhode_island_base_metric.json"))
    parser.add_argument("--sector-size", type=int, default=SECTOR_SIZE_M)
    parser.add_argument("--output", type=Path, default=Path("data/rhode_island_sector_index.json"))
    args = parser.parse_args()
    try:
        dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
        result = build_index(dataset, args.sector_size)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot build sector index: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {result['sector_count']} sector planning entries to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
