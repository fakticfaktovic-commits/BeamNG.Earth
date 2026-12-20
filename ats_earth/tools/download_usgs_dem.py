#!/usr/bin/env python3
"""Find and download USGS 3DEP DEM GeoTIFF products for Rhode Island."""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

API = "https://tnmaccess.nationalmap.gov/api/v1/products"
RI_BBOX = (-71.86, 41.14, -71.12, 42.02)
DATASETS = {
    "1m": "Digital Elevation Model (DEM) 1 meter",
    "1/3arcsec": "National Elevation Dataset (NED) 1/3 arc-second",
}

def query_products(bbox=RI_BBOX, dataset=DATASETS["1m"], page_size=100):
    params={"bbox":",".join(str(x) for x in bbox),"datasets":dataset,
            "prodFormats":"GeoTIFF","outputFormat":"JSON","max":page_size,"offset":0}
    products=[]
    while True:
        url=API+"?"+urllib.parse.urlencode(params)
        request=urllib.request.Request(url,headers={"User-Agent":"ATS-Earth-RI/1.0 (open geodata pipeline)"})
        with urllib.request.urlopen(request,timeout=60) as response:
            payload=json.loads(response.read().decode("utf-8"))
        batch=payload.get("items",[])
        if not isinstance(batch,list): raise ValueError("USGS API response has no products list")
        products.extend(batch)
        if len(batch)<page_size: break
        params["offset"]+=len(batch)
        if params["offset"]>=int(payload.get("total",params["offset"])): break
    return products

def safe_name(product):
    title=str(product.get("title") or product.get("sourceId") or "usgs_dem_tile")
    name=re.sub(r"[^A-Za-z0-9._-]+","_",title).strip("._")
    return (name[:120] or "usgs_dem_tile")

def download_file(url: str, destination: Path):
    request=urllib.request.Request(url,headers={"User-Agent":"ATS-Earth-RI/1.0"})
    with urllib.request.urlopen(request,timeout=180) as response, destination.open("wb") as target:
        while True:
            chunk=response.read(1024*1024)
            if not chunk: break
            target.write(chunk)

def download_products(products: list[dict[str,Any]], output_dir: Path):
    output_dir.mkdir(parents=True,exist_ok=True)
    downloaded=[]
    for product in products:
        url=product.get("downloadURL") or product.get("downloadUrl")
        if not isinstance(url,str) or not url.startswith("https://"):
            continue
        name=safe_name(product)
        archive=output_dir/(name+".zip")
        download_file(url,archive)
        extracted=[]
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                if info.is_dir() or not info.filename.lower().endswith((".tif",".tiff")):
                    continue
                leaf=Path(info.filename).name
                if not leaf: continue
                target=output_dir/(name+"_"+leaf)
                with zf.open(info) as source, target.open("wb") as dest:
                    while True:
                        chunk=source.read(1024*1024)
                        if not chunk: break
                        dest.write(chunk)
                extracted.append(str(target))
        archive.unlink(missing_ok=True)
        downloaded.append({"title":product.get("title"),"download_url":url,
                           "files":extracted,"size_bytes":product.get("sizeInBytes")})
    return downloaded

def mosaic_tiles(tile_paths: list[str], output_path: Path):
    try:
        import rasterio
        from rasterio.merge import merge
    except ImportError as exc:
        raise RuntimeError("install rasterio to mosaic DEM tiles: python -m pip install rasterio") from exc
    if not tile_paths: raise ValueError("no GeoTIFF tiles were downloaded")
    datasets=[rasterio.open(path) for path in tile_paths]
    try:
        crs={str(ds.crs) for ds in datasets}
        if len(crs)!=1: raise ValueError("DEM tiles use different CRSs; reproject them before mosaicking")
        mosaic,transform=merge(datasets)
        meta=datasets[0].meta.copy()
        meta.update(driver="GTiff",height=mosaic.shape[1],width=mosaic.shape[2],
                    transform=transform,count=mosaic.shape[0],compress="deflate",tiled=True)
        output_path.parent.mkdir(parents=True,exist_ok=True)
        with rasterio.open(output_path,"w",**meta) as dest: dest.write(mosaic)
        return {"crs":str(datasets[0].crs),"width":mosaic.shape[2],"height":mosaic.shape[1],
                "bounds":[float(x) for x in rasterio.transform.array_bounds(mosaic.shape[1],mosaic.shape[2],transform)]}
    finally:
        for ds in datasets: ds.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resolution",choices=tuple(DATASETS),default="1m")
    parser.add_argument("--output-dir",type=Path,default=Path("data/usgs_dem_tiles"))
    parser.add_argument("--mosaic",type=Path,default=Path("data/rhode_island_dem.tif"))
    parser.add_argument("--list-only",action="store_true",help="list products without downloading")
    args=parser.parse_args()
    try:
        products=query_products(dataset=DATASETS[args.resolution])
        print(f"USGS returned {len(products)} {args.resolution} DEM products for the Rhode Island bounding box")
        if args.list_only:
            for p in products: print(json.dumps({k:p.get(k) for k in ("title","downloadURL","sizeInBytes","publicationDate")},ensure_ascii=False))
            return 0
        downloaded=download_products(products,args.output_dir)
        tiles=[f for p in downloaded for f in p["files"]]
        if not tiles: raise ValueError("USGS returned no downloadable GeoTIFF tiles; try --resolution 1/3arcsec")
        mosaic_meta=mosaic_tiles(tiles,args.mosaic)
        manifest={"source":"USGS The National Map / 3DEP","dataset":DATASETS[args.resolution],
                  "bbox_wgs84":RI_BBOX,"products":downloaded,"tile_count":len(tiles),
                  "mosaic":str(args.mosaic),"mosaic_metadata":mosaic_meta,
                  "attribution":"U.S. Geological Survey; check individual product metadata and terms."}
        manifest_path=args.output_dir/"download_manifest.json"
        manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(f"Mosaicked {len(tiles)} tiles into {args.mosaic}")
        return 0
    except Exception as exc:
        print(f"ERROR: DEM download failed: {exc}",file=sys.stderr)
        return 2
if __name__=="__main__": raise SystemExit(main())
