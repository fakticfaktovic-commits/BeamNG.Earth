#!/usr/bin/env python3
"""Audit road endpoint connectivity and un-noded geometric crossings."""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])

def _intersection(a, b, c, d, eps=1e-8):
    r=(b[0]-a[0], b[1]-a[1]); s=(d[0]-c[0], d[1]-c[1])
    den=r[0]*s[1]-r[1]*s[0]
    q=(c[0]-a[0], c[1]-a[1])
    if abs(den) < eps:
        return None
    t=(q[0]*s[1]-q[1]*s[0])/den
    u=(q[0]*r[1]-q[1]*r[0])/den
    if -eps <= t <= 1+eps and -eps <= u <= 1+eps:
        return [round(a[0]+t*r[0],3), round(a[1]+t*r[1],3)], t, u
    return None

def _grade(props):
    return (str(props.get("layer", "0")), props.get("bridge") == "yes",
            props.get("tunnel") == "yes")

def audit_topology(dataset: dict[str, Any], cell_size: float = 100.0) -> dict[str, Any]:
    if not isinstance(dataset, dict) or dataset.get("type") != "ATS_EARTH_RHODE_ISLAND_BASE":
        raise ValueError("input must be an ATS_EARTH_RHODE_ISLAND_BASE dataset")
    if not isinstance(dataset.get("features"), list) or cell_size <= 0:
        raise ValueError("dataset features and positive cell size are required")
    roads=[]
    endpoints=defaultdict(set)
    cells=defaultdict(list)
    segments=[]
    for fi, feature in enumerate(dataset["features"]):
        if not isinstance(feature,dict): raise ValueError(f"feature {fi} is invalid")
        p=feature.get("properties") or {}
        if p.get("source_kind")!="road": continue
        coords=p.get("ats_earth_local_m")
        if not isinstance(coords,list) or len(coords)<2:
            raise ValueError(f"road feature {fi} has invalid projected geometry")
        pts=[]
        for point in coords:
            if not isinstance(point,list) or len(point)<2 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in point[:2]):
                raise ValueError(f"road feature {fi} has invalid vertex")
            pts.append((float(point[0]),float(point[1])))
        ni=len(roads); roads.append({"feature_index":fi,"props":p,"points":pts})
        ids=p.get("osm_node_ids") or []
        for end,pt,node in ((0,pts[0],ids[0] if len(ids)==len(pts) else None),
                            (1,pts[-1],ids[-1] if len(ids)==len(pts) else None)):
            key=f"node:{node}" if node is not None else f"xy:{pt[0]:.3f},{pt[1]:.3f}"
            endpoints[key].add(ni)
        for si,(a,b) in enumerate(zip(pts,pts[1:])):
            if a==b: continue
            segid=len(segments); segments.append((ni,si,a,b,_grade(p)))
            minx,maxx=sorted((a[0],b[0])); miny,maxy=sorted((a[1],b[1]))
            x0,x1=math.floor(minx/cell_size),math.floor(maxx/cell_size)
            y0,y1=math.floor(miny/cell_size),math.floor(maxy/cell_size)
            if (x1-x0+1)*(y1-y0+1)>10000: raise ValueError("segment spans too many audit grid cells")
            for x in range(x0,x1+1):
                for y in range(y0,y1+1): cells[(x,y)].append(segid)

    pairs=set()
    for ids in cells.values():
        for i in range(len(ids)):
            for j in range(i+1,len(ids)):
                a,b=ids[i],ids[j]
                if segments[a][0]!=segments[b][0]: pairs.add((min(a,b),max(a,b)))
    crossings=[]
    for ia,ib in sorted(pairs):
        ra,sa,a,b,ga=segments[ia]; rb,sb,c,d,gb=segments[ib]
        hit=_intersection(a,b,c,d)
        if hit is None: continue
        point,t,u=hit
        if ga==gb:
            kind="same_grade_un_noded"
        else:
            kind="grade_separated_or_tag_mismatch"
        crossings.append({"road_feature_indices":[roads[ra]["feature_index"],roads[rb]["feature_index"]],
                          "segment_indices":[sa,sb],"position_local_m":point,"classification":kind,
                          "grade_tags":[list(ga),list(gb)]})
    junctions=sum(1 for v in endpoints.values() if len(v)>1)
    degree=Counter(len(v) for v in endpoints.values())
    return {
        "type":"ATS_EARTH_ROAD_TOPOLOGY_AUDIT","version":1,
        "summary":{"road_count":len(roads),"segment_count":len(segments),
                   "endpoint_count":len(endpoints),"shared_endpoint_junctions":junctions,
                   "dangling_endpoints":sum(1 for v in endpoints.values() if len(v)==1),
                   "endpoint_degree_histogram":dict(sorted(degree.items())),
                   "same_grade_un_noded_crossings":sum(x["classification"]=="same_grade_un_noded" for x in crossings),
                   "grade_separated_or_tag_mismatch_crossings":sum(x["classification"]!="same_grade_un_noded" for x in crossings)},
        "crossings":crossings,
        "limitations":["Planar segment intersections are candidates, not proof of a drivable junction.",
                       "Grade classification uses OSM layer, bridge and tunnel tags; missing or wrong tags can misclassify crossings.",
                       "Overlapping/collinear segments are not classified as crossings.",
                       "Endpoint counts use OSM node IDs where available, otherwise coordinates rounded to millimetres.",
                       "No native SCS road nodes or sectors are written."],
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset",nargs="?",type=Path,default=Path("data/rhode_island_base_metric.json"))
    parser.add_argument("--output",type=Path,default=Path("data/rhode_island_topology_audit.json"))
    parser.add_argument("--cell-size",type=float,default=100.0)
    args=parser.parse_args()
    try:
        result=audit_topology(json.loads(args.dataset.read_text(encoding="utf-8")),args.cell_size)
    except (OSError,json.JSONDecodeError,ValueError,TypeError) as exc:
        print(f"ERROR: cannot audit road topology: {exc}",file=sys.stderr); return 2
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Audited {result['summary']['road_count']} roads: {result['summary']['same_grade_un_noded_crossings']} same-grade crossing candidates, {result['summary']['dangling_endpoints']} dangling endpoints")
    return 0
if __name__=="__main__": raise SystemExit(main())
