#!/usr/bin/env python3
"""Create an SCS-editor handoff manifest from metric roads and optional DEM profiles."""
from __future__ import annotations
import argparse, json, math, sys
from collections import defaultdict
from pathlib import Path
from typing import Any

def _point_key(point: list[float], node_id: Any = None) -> str:
    return f"osm-node:{node_id}" if node_id is not None else f"xy:{point[0]:.3f},{point[1]:.3f}"

def _elevation_by_feature(elevation: dict[str, Any] | None) -> dict[int, dict[str, Any]]:
    if elevation is None: return {}
    if not isinstance(elevation, dict) or elevation.get("type") != "ATS_EARTH_ROAD_ELEVATION_PROFILES":
        raise ValueError("elevation input must be an ATS_EARTH_ROAD_ELEVATION_PROFILES dataset")
    profiles=elevation.get("profiles")
    if not isinstance(profiles,list): raise ValueError("elevation dataset has no profiles list")
    result={}
    for profile in profiles:
        if not isinstance(profile,dict) or not isinstance(profile.get("source_feature_index"),int):
            raise ValueError("elevation profile has invalid source_feature_index")
        idx=profile["source_feature_index"]
        if idx in result: raise ValueError(f"duplicate elevation profile for source feature {idx}")
        vertices=profile.get("vertices_local_m")
        if not isinstance(vertices,list) or not vertices:
            raise ValueError(f"elevation profile {idx} has no vertices")
        for vertex in vertices:
            if not isinstance(vertex,list) or len(vertex)<3 or not all(
                isinstance(v,(int,float)) and math.isfinite(v) for v in vertex[:2]
            ) or (vertex[2] is not None and (not isinstance(vertex[2],(int,float)) or not math.isfinite(vertex[2]))):
                raise ValueError(f"elevation profile {idx} has invalid 3D vertex")
        result[idx]=profile
    return result

def build_manifest(dataset: dict[str, Any], elevation: dict[str, Any] | None = None) -> dict[str, Any]:
    if not isinstance(dataset,dict) or dataset.get("type")!="ATS_EARTH_RHODE_ISLAND_BASE":
        raise ValueError("input must be an ATS_EARTH_RHODE_ISLAND_BASE dataset")
    features=dataset.get("features")
    if not isinstance(features,list): raise ValueError("dataset has no feature list")
    profiles=_elevation_by_feature(elevation)
    roads=[]; places=[]; node_roads: dict[str,set[int]]=defaultdict(set)
    node_positions: dict[str,list[float]]={}; total_length=0.0; matched=0; valid=0; missing=0
    for source_index,feature in enumerate(features):
        if not isinstance(feature,dict): raise ValueError(f"feature {source_index} is invalid")
        props=feature.get("properties") or {}; coords=props.get("ats_earth_local_m")
        if props.get("source_kind")=="place":
            if not isinstance(coords,list) or len(coords)<2: raise ValueError(f"place feature {source_index} has invalid projected point")
            places.append({"source_feature_index":source_index,"name":props.get("name"),
                "place_type":props.get("place"),"osm_type":props.get("osm_type"),
                "osm_id":props.get("osm_id"),"position_local_m":coords})
            continue
        if props.get("source_kind")!="road": continue
        if not isinstance(coords,list) or len(coords)<2: raise ValueError(f"road feature {source_index} has invalid projected line")
        if any(not isinstance(p,list) or len(p)<2 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in p[:2]) for p in coords):
            raise ValueError(f"road feature {source_index} has invalid projected vertices")
        node_ids=props.get("osm_node_ids") or []
        start_id=node_ids[0] if len(node_ids)==len(coords) else None
        end_id=node_ids[-1] if len(node_ids)==len(coords) else None
        start=[round(float(coords[0][0]),3),round(float(coords[0][1]),3)]
        end=[round(float(coords[-1][0]),3),round(float(coords[-1][1]),3)]
        start_key,end_key=_point_key(start,start_id),_point_key(end,end_id)
        length=sum(math.hypot(float(b[0])-float(a[0]),float(b[1])-float(a[1])) for a,b in zip(coords,coords[1:]))
        if not math.isfinite(length): raise ValueError(f"road feature {source_index} has invalid length")
        record={"road_index":len(roads),"source_feature_index":source_index,"osm_way_id":props.get("osm_way_id"),
            "name":props.get("name"),"highway":props.get("highway"),"ref":props.get("ref"),
            "oneway":props.get("oneway"),"maxspeed":props.get("maxspeed"),
            "access":{key:props[key] for key in ("access","vehicle","motor_vehicle","hgv","goods","truck",
                "maxheight","maxweight","maxwidth","maxlength") if key in props},
            "start_node_key":start_key,"end_node_key":end_key,"start_local_m":start,"end_local_m":end,
            "length_m":round(length,3),"vertices_local_m":coords}
        profile=profiles.get(source_index)
        if profile is not None:
            if profile.get("osm_way_id") is not None and props.get("osm_way_id") is not None and str(profile["osm_way_id"])!=str(props["osm_way_id"]):
                raise ValueError(f"elevation profile OSM way mismatch at source feature {source_index}")
            record["elevation"]={"vertices_local_m":profile["vertices_local_m"],
                "sample_spacing_m":profile.get("sample_spacing_m"),
                "sample_count":profile.get("sample_count",len(profile["vertices_local_m"])),
                "valid_sample_count":profile.get("valid_sample_count",0),
                "missing_sample_count":profile.get("missing_sample_count",0),
                "min_ground_elevation_m":profile.get("min_ground_elevation_m"),
                "max_ground_elevation_m":profile.get("max_ground_elevation_m"),
                "manual_vertical_review":bool(profile.get("manual_vertical_review"))}
            matched+=1; valid+=record["elevation"]["valid_sample_count"]; missing+=record["elevation"]["missing_sample_count"]
        roads.append(record); total_length+=length
        for key,point in ((start_key,start),(end_key,end)):
            node_roads[key].add(record["road_index"]); node_positions.setdefault(key,point)
    unknown=set(profiles)-{r["source_feature_index"] for r in roads}
    if unknown: raise ValueError(f"elevation profiles reference non-road or missing feature indices: {sorted(unknown)[:10]}")
    junctions=[{"node_key":key,"position_local_m":node_positions[key],"road_indices":sorted(indices),"degree":len(indices)}
        for key,indices in sorted(node_roads.items()) if len(indices)>1]
    result={"type":"ATS_EARTH_SCS_EDITOR_HANDOFF","version":2 if elevation is not None else 1,
        "projected_crs":dataset.get("projected_crs"),"coordinate_unit":"metre",
        "target_scale":"1 game metre per 1 real metre (unverified)",
        "summary":{"road_count":len(roads),"place_count":len(places),"junction_count":len(junctions),
            "road_network_length_m":round(total_length,3),"roads_with_elevation":matched,
            "valid_elevation_samples":valid,"missing_elevation_samples":missing},
        "roads":roads,"places":places,"junctions":junctions,
        "limitations":["This is an editor handoff manifest, not native SCS map data.",
            "Only shared OSM endpoint node IDs or matching endpoints are treated as junctions; interior crossings need explicit OSM topology or manual review.",
            "Road centerlines do not encode lane widths, banking, intersections, or SCS road templates.",
            "Access restrictions are carried through for review; they are not automatically interpreted as permission to drive."]}
    if elevation is not None:
        result["elevation_source"]={"dem":elevation.get("dem"),"vertical_values":elevation.get("vertical_values"),
            "summary":elevation.get("summary"),"limitations":elevation.get("limitations",[])}
        result["limitations"].append("Attached elevations are DEM ground samples, not bridge deck or tunnel floor heights.")
    return result

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset",nargs="?",type=Path,default=Path("data/rhode_island_base_metric.json"))
    parser.add_argument("--elevation",type=Path,help="optional output from sample_road_elevations.py")
    parser.add_argument("--output",type=Path,default=Path("data/rhode_island_editor_handoff.json"))
    args=parser.parse_args()
    try:
        dataset=json.loads(args.dataset.read_text(encoding="utf-8"))
        elevation=json.loads(args.elevation.read_text(encoding="utf-8")) if args.elevation else None
        result=build_manifest(dataset,elevation)
    except (OSError,json.JSONDecodeError,ValueError,TypeError) as exc:
        print(f"ERROR: cannot build editor handoff: {exc}",file=sys.stderr); return 2
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Wrote {result['summary']['road_count']} roads, {result['summary']['junction_count']} junctions, "
          f"{result['summary']['place_count']} places and {result['summary']['roads_with_elevation']} elevation profiles to {args.output}")
    return 0
if __name__=="__main__": raise SystemExit(main())
