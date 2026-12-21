#!/usr/bin/env python3
"""Build a narrowly scoped ATS Road Trip economy .scs from extracted game data.

The builder never invents SII attributes: it only modifies keys explicitly
listed in the JSON config and fails if a configured key is absent/ambiguous.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

ASSIGNMENT = re.compile(
    r"^(\\s*)([A-Za-z_][A-Za-z0-9_]*)\\s*:\\s*"
    r"([-+]?(?:\\d+\\.?\\d*|\\.\\d+)(?:[eE][-+]?\\d+)?)"
    r"(\\s*(?:#.*)?)$"
)


def patch_sii(source: str, overrides: dict[str, float]) -> tuple[str, dict[str, tuple[float, float]]]:
    if "SiiNunit" not in source:
        raise ValueError("Input does not look like an SII unit file.")
    found: dict[str, int] = {}
    changed: dict[str, tuple[float, float]] = {}
    output: list[str] = []

    for line in source.splitlines(keepends=True):
        ending = "\\n" if line.endswith("\\n") else ""
        body = line[:-1] if ending else line
        match = ASSIGNMENT.match(body)
        if not match:
            output.append(line)
            continue
        indent, key, raw_value, suffix = match.groups()
        if key not in overrides:
            output.append(line)
            continue
        found[key] = found.get(key, 0) + 1
        old = float(raw_value)
        new = old * float(overrides[key])
        if not (new == new and abs(new) != float("inf")):
            raise ValueError(f"Non-finite result for {key}")
        rendered = f"{new:.6f}".rstrip("0").rstrip(".")
        output.append(f"{indent}{key}: {rendered}{suffix}{ending}")
        changed[key] = (old, new)

    missing = sorted(set(overrides) - set(found))
    duplicate = sorted(key for key, count in found.items() if count != 1)
    if missing:
        raise ValueError("Configured SII keys not found: " + ", ".join(missing))
    if duplicate:
        raise ValueError("Configured SII keys occur more than once: " + ", ".join(duplicate))
    return "".join(output), changed


def load_config(path: Path) -> dict[str, float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported override config schema.")
    overrides = data.get("multipliers", {})
    if not isinstance(overrides, dict):
        raise ValueError("'multipliers' must be a JSON object.")
    clean: dict[str, float] = {}
    for key, value in overrides.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise ValueError(f"Invalid SII key: {key}")
        factor = float(value)
        if not (factor > 0 and factor < 10):
            raise ValueError(f"Multiplier for {key} must be greater than 0 and below 10.")
        clean[key] = factor
    return clean


def main() -> None:
    parser = argparse.ArgumentParser(description="Build American Dream: Road Trip Empire .scs")
    parser.add_argument("--input", required=True, type=Path, help="Extracted ATS 1.62 def/car_economy_data.sii")
    parser.add_argument("--config", type=Path, default=Path(__file__).parents[1] / "config/economy_overrides.json")
    parser.add_argument("--output", type=Path, default=Path("American_Dream_Road_Trip_Empire.scs"))
    args = parser.parse_args()

    overrides = load_config(args.config)
    if not overrides:
        raise SystemExit("No verified overrides configured yet; refusing to build an unchanged or misleading mod.")

    source = args.input.read_text(encoding="utf-8-sig")
    patched, changes = patch_sii(source, overrides)
    manifest = '''SiiNunit
{
mod_package : .ad_rte
{
    package_version: "0.1.0"
    display_name: "American Dream: Road Trip Empire"
    author: "American Dream Project"
    category[]: "other"
}
}
'''
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.sii", manifest)
        archive.writestr("def/car_economy_data.sii", patched)

    print(f"Built {args.output}")
    for key, (old, new) in changes.items():
        print(f"  {key}: {old:g} -> {new:g} (x{overrides[key]:g})")


if __name__ == "__main__":
    main()
