#!/usr/bin/env python3
"""Audit DEM coverage and elevation ranges for the 4 km planning sectors."""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
from typing import Any
from pyproj import Transformer

def build_terrain_index(sectors: dict[str,Any], dem_path: str|Path, grid_spacing_m: float=100.0) -> dict[str,Any]:
    if not isinstance(sectors,dict) or sectors.get("type")!="ATS_EARTH_SECTOR_PLANNING_INDEX":
        raise ValueError("input must be an ATS_EARTH_SECTOR_PLANNING_INDEX dataset")
    if not isinstance(grid_spacing_m,(int,float)) or not math.isfinite(grid_spacing_m) or grid_spacing_m<=0:
        raise ValueError("grid spacing must be a positive finite number")
    entries=sectors.get("sectors")
    size=sectors.get("sector_size_m")
    if not isinstance(entries,list) or not isinstance(size,(int,float)) or size<=0:
        raise ValueError("sector index has invalid sectors or sector size")
    try:
        import rasterio
    except ImportError as exc:
        raise RuntimeError("install rasterio to inspect DEM coverage") from exc
    output=[]; all_values=[]; valid_total=0; missing_total=0
    with rasterio.open(dem_path) as dem:
        if not dem.crs: raise ValueError("DEM has no CRS")
        transformer=Transformer.from_crs(sectors.get("projected_crs") or "EPSG:32130",dem.crs,always_xy=True)
        for sector in entries:
            bounds=sector.get("bounds_local_m") or {}
            try:
                x0,y0,x1,y1=(float(bounds[k]) for k in ("min_x","min_y","max_x","max_y"))
            except (KeyError,TypeError,ValueError) as exc: raise ValueError("sector has invalid bounds") from exc
            if not all(math.isfinite(v) for v in (x0,y0,x1,y1)) or x1<=x0 or y1<=y0:
                raise ValueError("sector bounds must be finite and have positive area")
            nx=max(1,math.ceil((x1-x0)/grid_spacing_m)); ny=max(1,math.ceil((y1-y0)/grid_spacing_m))
            coords=[]
            for iy in range(ny):
                y=y0+(iy+0.5)*(y1-y0)/ny
                for ix in range(nx):
                    x=x0+(ix+0.5)*(x1-x0)/nx
                    coords.append(transformer.transform(x,y))
            values=[]; missing=0
            for sample in dem.sample(coords,masked=True):
                if len(sample)==0 or getattr(sample,"mask",[False])[0]:
                    missing+=1; continue
                z=float(sample[0])
                if not math.isfinite(z) or (dem.nodata is not None and z==dem.nodata):
                    missing+=1; continue
                values.append(z)
            count=len(coords); valid_total+=len(values); missing_total+=missing; all_values.extend(values)
            output.append({"sector_id":sector.get("sector_id"),"column":sector.get("column"),"row":sector.get("row"),
                "bounds_local_m":bounds,"sample_count":count,"valid_samples":len(values),"missing_samples":missing,
                "coverage_fraction":round(len(values)/count,6) if count else 0,
                "ground_elevation_min_m":round(min(values),3) if values else None,
                "ground_elevation_max_m":round(max(values),3) if values else None,
                "ground_elevation_mean_m":round(sum(values)/len(values),3) if values else None,
                "road_count":(sector.get("counts") or {}).get("roads",0)})
        metadata={"crs":str(dem.crs),"bounds":[dem.bounds.left,dem.bounds.bottom,dem.bounds.right,dem.bounds.top],
            "width":dem.width,"height":dem.height,"nodata":dem.nodata,"source_file":Path(dem_path).name}
    return {"type":"ATS_EARTH_TERRAIN_SECTOR_COVERAGE","version":1,"sector_size_m":size,
        "projected_crs":sectors.get("projected_crs"),"dem":metadata,
        "sampling_grid_spacing_m":grid_spacing_m,
        "summary":{"sector_count":len(output),"fully_covered_sectors":sum(s["coverage_fraction"]==1 for s in output),
            "partially_covered_sectors":sum(0<s["coverage_fraction"]<1 for s in output),
            "uncovered_sectors":sum(s["coverage_fraction"]==0 for s in output),
            "valid_samples":valid_total,"missing_samples":missing_total,
            "ground_elevation_min_m":round(min(all_values),3) if all_values else None,
            "ground_elevation_max_m":round(max(all_values),3) if all_values else None},
        "sectors":output,
        "limitations":["Coverage is estimated from a regular grid of sample points, not every raster pixel.",
            "Elevations are DEM ground values; bridges, tunnels, retaining structures and road cuts need separate treatment.",
            "This is terrain coverage metadata, not a terrain heightmap or native SCS sector file.",
            "Check DEM horizontal and vertical datums before export to the game."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sector_index",nargs="?",type=Path,default=Path("data/rhode_island_sector_index.json"))
    parser.add_argument("dem",type=Path)
    parser.add_argument("--spacing",type=float,default=100.0)
    parser.add_argument("--output",type=Path,default=Path("data/rhode_island_terrain_sector_coverage.json"))
    args=parser.parse_args()
    try:
        result=build_terrain_index(json.loads(args.sector_index.read_text(encoding="utf-8")),args.dem,args.spacing)
    except (OSError,json.JSONDecodeError,ValueError,TypeError,RuntimeError) as exc:
        print(f"ERROR: cannot build terrain sector coverage: {exc}",file=sys.stderr); return 2
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Wrote terrain coverage for {result['summary']['sector_count']} sectors to {args.output}")
    return 0
if __name__=="__main__": raise SystemExit(main())
