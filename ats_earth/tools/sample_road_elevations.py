#!/usr/bin/env python3
"""Sample a local DEM along projected road centre-lines and build 3D profiles."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from pyproj import Transformer

def densify(points: list[list[float]], spacing_m: float) -> list[list[float]]:
    if spacing_m <= 0 or not math.isfinite(spacing_m):
        raise ValueError("sample spacing must be a positive finite number")
    if len(points) < 2:
        raise ValueError("road line needs at least two points")
    out = [[float(points[0][0]), float(points[0][1])]]
    for a,b in zip(points,points[1:]):
        dx=float(b[0])-float(a[0]); dy=float(b[1])-float(a[1])
        length=math.hypot(dx,dy)
        if not math.isfinite(length): raise ValueError("invalid road segment")
        steps=max(1,math.ceil(length/spacing_m))
        for i in range(1,steps+1):
            t=i/steps
            out.append([float(a[0])+dx*t,float(a[1])+dy*t])
    return out

def sample_dataset(dataset: dict[str,Any], dem_path: str|Path, spacing_m: float=25.0) -> dict[str,Any]:
    if not isinstance(dataset,dict) or dataset.get("type")!="ATS_EARTH_RHODE_ISLAND_BASE":
        raise ValueError("input must be an ATS_EARTH_RHODE_ISLAND_BASE dataset")
    if not isinstance(dataset.get("features"),list): raise ValueError("dataset has no feature list")
    try:
        import rasterio
    except ImportError as exc:
        raise RuntimeError("install rasterio to sample a GeoTIFF DEM: python -m pip install rasterio") from exc
    profiles=[]; valid_total=0; missing_total=0; elevations=[]
    with rasterio.open(dem_path) as dem:
        if not dem.crs: raise ValueError("DEM has no CRS; georeferencing is required")
        transformer=Transformer.from_crs(dataset.get("projected_crs") or "EPSG:32130",dem.crs,always_xy=True)
        for fi,feature in enumerate(dataset["features"]):
            props=(feature or {}).get("properties") or {}
            if props.get("source_kind")!="road": continue
            xy=props.get("ats_earth_local_m")
            if not isinstance(xy,list) or len(xy)<2: raise ValueError(f"road feature {fi} has invalid projected line")
            samples=densify(xy,spacing_m)
            raster_xy=[transformer.transform(p[0],p[1]) for p in samples]
            raw=list(dem.sample(raster_xy,masked=True))
            xyz=[]; valid=[]
            for point,value in zip(samples,raw):
                z=float(value[0]) if len(value) and not getattr(value,"mask",[False])[0] else None
                if z is not None and math.isfinite(z):
                    xyz.append([round(point[0],3),round(point[1],3),round(z,3)])
                    valid.append(z); elevations.append(z); valid_total+=1
                else:
                    xyz.append([round(point[0],3),round(point[1],3),None]); missing_total+=1
            profiles.append({"source_feature_index":fi,"osm_way_id":props.get("osm_way_id"),
                             "name":props.get("name"),"highway":props.get("highway"),
                             "sample_spacing_m":spacing_m,"sample_count":len(xyz),
                             "valid_sample_count":len(valid),"missing_sample_count":len(xyz)-len(valid),
                             "min_ground_elevation_m":round(min(valid),3) if valid else None,
                             "max_ground_elevation_m":round(max(valid),3) if valid else None,
                             "vertices_local_m":xyz,
                             "manual_vertical_review":props.get("bridge")=="yes" or props.get("tunnel")=="yes"})
        dem_meta={"crs":str(dem.crs),"bounds":[dem.bounds.left,dem.bounds.bottom,dem.bounds.right,dem.bounds.top],
                  "width":dem.width,"height":dem.height,"nodata":dem.nodata,"source_file":Path(dem_path).name}
    return {"type":"ATS_EARTH_ROAD_ELEVATION_PROFILES","version":1,
            "projected_crs":dataset.get("projected_crs"),"coordinate_unit":"metre",
            "vertical_values":"DEM ground elevation in source vertical datum; not bridge deck or tunnel floor",
            "dem":dem_meta,
            "summary":{"road_count":len(profiles),"valid_samples":valid_total,"missing_samples":missing_total,
                       "elevation_min_m":round(min(elevations),3) if elevations else None,
                       "elevation_max_m":round(max(elevations),3) if elevations else None},
            "profiles":profiles,
            "limitations":["DEM values are ground elevations, not road deck elevations.",
                           "Bridge and tunnel profiles require manual structure modelling and vertical clearance review.",
                           "Horizontal and vertical datum compatibility must be checked before native SCS export.",
                           "No SCS road items, road looks or binary sector files are generated."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset",nargs="?",type=Path,default=Path("data/rhode_island_base_metric.json"))
    parser.add_argument("dem",type=Path,help="georeferenced DEM GeoTIFF covering Rhode Island")
    parser.add_argument("--spacing",type=float,default=25.0,help="maximum spacing between samples in metres")
    parser.add_argument("--output",type=Path,default=Path("data/rhode_island_road_elevation.json"))
    args=parser.parse_args()
    try:
        result=sample_dataset(json.loads(args.dataset.read_text(encoding="utf-8")),args.dem,args.spacing)
    except (OSError,json.JSONDecodeError,ValueError,TypeError,RuntimeError) as exc:
        print(f"ERROR: cannot sample road elevations: {exc}",file=sys.stderr); return 2
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Wrote {result['summary']['valid_samples']} valid elevation samples for {result['summary']['road_count']} roads to {args.output}")
    return 0
if __name__=="__main__": raise SystemExit(main())
