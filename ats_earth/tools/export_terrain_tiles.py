#!/usr/bin/env python3
"""Export aligned, per-sector terrain GeoTIFF tiles from a georeferenced DEM."""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
from typing import Any
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling

def tile_spec(sector: dict[str,Any], resolution_m: float) -> dict[str,Any]:
    if not isinstance(resolution_m,(int,float)) or not math.isfinite(resolution_m) or resolution_m<=0:
        raise ValueError("terrain resolution must be a positive finite number")
    bounds=sector.get("bounds_local_m") or {}
    try: x0,y0,x1,y1=(float(bounds[k]) for k in ("min_x","min_y","max_x","max_y"))
    except (KeyError,TypeError,ValueError) as exc: raise ValueError("sector has invalid bounds") from exc
    if not all(math.isfinite(v) for v in (x0,y0,x1,y1)) or x1<=x0 or y1<=y0:
        raise ValueError("sector bounds must be finite and have positive area")
    width=round((x1-x0)/resolution_m); height=round((y1-y0)/resolution_m)
    if width<=0 or height<=0 or not math.isclose(width*resolution_m,x1-x0,rel_tol=0,abs_tol=1e-6) or not math.isclose(height*resolution_m,y1-y0,rel_tol=0,abs_tol=1e-6):
        raise ValueError("sector dimensions must be exact multiples of terrain resolution")
    return {"sector_id":str(sector.get("sector_id") or f"{sector.get('column')}_{sector.get('row')}"),
        "bounds_local_m":[x0,y0,x1,y1],"width":width,"height":height,
        "transform":[resolution_m,0,x0,0,-resolution_m,y1]}

def export_tiles(sector_index: dict[str,Any], dem_path: str|Path, output_dir: str|Path,
                 resolution_m: float=5.0, resampling_name: str="bilinear") -> dict[str,Any]:
    if not isinstance(sector_index,dict) or sector_index.get("type")!="ATS_EARTH_SECTOR_PLANNING_INDEX":
        raise ValueError("input must be an ATS_EARTH_SECTOR_PLANNING_INDEX dataset")
    sectors=sector_index.get("sectors")
    if not isinstance(sectors,list): raise ValueError("sector index has no sectors list")
    methods={"nearest":Resampling.nearest,"bilinear":Resampling.bilinear,"cubic":Resampling.cubic}
    if resampling_name not in methods: raise ValueError("resampling must be nearest, bilinear, or cubic")
    output=Path(output_dir); output.mkdir(parents=True,exist_ok=True)
    records=[]
    with rasterio.open(dem_path) as source:
        if not source.crs: raise ValueError("DEM has no CRS")
        target_crs=sector_index.get("projected_crs") or "EPSG:32130"
        for sector in sectors:
            spec=tile_spec(sector,resolution_m)
            width,height=spec["width"],spec["height"]
            x0,y0,x1,y1=spec["bounds_local_m"]
            transform=from_origin(x0,y1,resolution_m,resolution_m)
            nodata=source.nodata if source.nodata is not None else -9999.0
            destination=__import__("numpy").full((height,width),nodata,dtype="float32")
            reproject(source=rasterio.band(source,1),destination=destination,
                src_transform=source.transform,src_crs=source.crs,src_nodata=source.nodata,
                dst_transform=transform,dst_crs=target_crs,dst_nodata=nodata,
                resampling=methods[resampling_name],init_dest_nodata=True)
            filename=f"terrain_{spec['sector_id']}.tif"
            path=output/filename
            profile={"driver":"GTiff","height":height,"width":width,"count":1,"dtype":"float32",
                "crs":target_crs,"transform":transform,"nodata":nodata,"compress":"deflate",
                "predictor":3,"tiled":True}
            with rasterio.open(path,"w",**profile) as target: target.write(destination,1)
            valid=destination[destination!=nodata]
            records.append({"sector_id":spec["sector_id"],"file":filename,"width":width,"height":height,
                "resolution_m":resolution_m,"bounds_local_m":spec["bounds_local_m"],
                "valid_pixel_count":int(valid.size),"nodata_pixel_count":int(destination.size-valid.size),
                "elevation_min_m":float(valid.min()) if valid.size else None,
                "elevation_max_m":float(valid.max()) if valid.size else None})
    manifest={"type":"ATS_EARTH_TERRAIN_HEIGHTMAP_TILES","version":1,
        "source_dem":Path(dem_path).name,"target_crs":sector_index.get("projected_crs") or "EPSG:32130",
        "sector_size_m":sector_index.get("sector_size_m"),"resolution_m":resolution_m,
        "resampling":resampling_name,"tile_count":len(records),"tiles":records,
        "limitations":["Tiles are GeoTIFF height rasters in the project metric CRS, not native SCS terrain sectors.",
            "The requested resolution may be coarser than the source DEM; resampling does not add real terrain detail.",
            "No vertical datum conversion is performed. Confirm vertical units and datum before game integration.",
            "Nodata pixels remain nodata and need a deliberate fill or clipping policy before final terrain export.",
            "Road cuts, embankments, bridges, tunnels and retaining structures are not modelled."]}
    (output/"terrain_tiles_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return manifest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sector_index",nargs="?",type=Path,default=Path("data/rhode_island_sector_index.json"))
    parser.add_argument("dem",type=Path)
    parser.add_argument("--output-dir",type=Path,default=Path("data/terrain_tiles"))
    parser.add_argument("--resolution",type=float,default=5.0,help="target pixel size in metres")
    parser.add_argument("--resampling",choices=("nearest","bilinear","cubic"),default="bilinear")
    args=parser.parse_args()
    try:
        index=json.loads(args.sector_index.read_text(encoding="utf-8"))
        result=export_tiles(index,args.dem,args.output_dir,args.resolution,args.resampling)
    except (OSError,json.JSONDecodeError,ValueError,TypeError,RuntimeError) as exc:
        print(f"ERROR: terrain tile export failed: {exc}",file=sys.stderr); return 2
    print(f"Exported {result['tile_count']} terrain tiles to {args.output_dir}")
    return 0
if __name__=="__main__": raise SystemExit(main())
