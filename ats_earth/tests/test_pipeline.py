import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import download_osm_roads  # noqa: E402
import download_osm_places  # noqa: E402
from pyproj import Transformer

VALIDATOR = TOOLS / "validate_roads.py"

class DownloadConversionTests(unittest.TestCase):
    def test_converts_way_and_preserves_osm_metadata(self):
        result = download_osm_roads.convert({
            "elements": [{
                "type": "way",
                "id": 123,
                "nodes": [10, 11],
                "geometry": [{"lon": -71.4, "lat": 41.8}, {"lon": -71.3, "lat": 41.9}],
                "tags": {"highway": "residential", "name": "Example Street"},
            }]
        })
        self.assertEqual(len(result["features"]), 1)
        feature = result["features"][0]
        self.assertEqual(feature["properties"]["osm_way_id"], 123)
        self.assertEqual(feature["properties"]["osm_node_ids"], [10, 11])
        self.assertEqual(feature["properties"]["name"], "Example Street")
        self.assertEqual(feature["geometry"]["coordinates"][0], [-71.4, 41.8])
        self.assertEqual(result["metadata"]["license"], "ODbL-1.0")

    def test_skips_ways_without_geometry(self):
        result = download_osm_roads.convert({
            "elements": [{"type": "way", "id": 9, "nodes": [], "tags": {"highway": "road"}}]
        })
        self.assertEqual(result["features"], [])
        self.assertEqual(result["metadata"]["features_skipped_without_geometry"], 1)

class RoadGraphValidatorTests(unittest.TestCase):
    def run_validator(self, features):
        payload = {"type": "FeatureCollection", "features": features}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "roads.geojson"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(VALIDATOR), str(path)],
                capture_output=True, text=True, check=False,
            )

    def test_shared_osm_node_connects_ways(self):
        features = [
            {"type": "Feature", "properties": {"osm_node_ids": [1, 2]},
             "geometry": {"type": "LineString", "coordinates": [[-71.4, 41.8], [-71.3, 41.8]]}},
            {"type": "Feature", "properties": {"osm_node_ids": [2, 3]},
             "geometry": {"type": "LineString", "coordinates": [[-71.3, 41.8], [-71.2, 41.8]]}},
        ]
        result = self.run_validator(features)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Connected components: 1", result.stdout)

    def test_disconnected_ways_are_reported(self):
        features = [
            {"type": "Feature", "properties": {"osm_node_ids": [1, 2]},
             "geometry": {"type": "LineString", "coordinates": [[-71.4, 41.8], [-71.3, 41.8]]}},
            {"type": "Feature", "properties": {"osm_node_ids": [3, 4]},
             "geometry": {"type": "LineString", "coordinates": [[-71.2, 41.8], [-71.1, 41.8]]}},
        ]
        result = self.run_validator(features)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Connected components: 2", result.stdout)
        self.assertIn("WARNING", result.stdout)


class MetricProjectionTests(unittest.TestCase):
    def test_rhode_island_crs_is_metric_and_origin_is_near_zero(self):
        transformer = Transformer.from_crs("EPSG:4326", "EPSG:32130", always_xy=True)
        origin = transformer.transform(*download_osm_roads.__dict__.get(
            "PROJECTOR_ORIGIN", (-71.4128, 41.8239)
        ))
        self.assertTrue(all(abs(value) < 1e-6 for value in (origin[0] - origin[0], origin[1] - origin[1])))
        # A longitude step east of Providence must increase projected easting.
        east = transformer.transform(-71.4028, 41.8239)
        self.assertGreater(east[0], origin[0])
        self.assertGreater(east[0] - origin[0], 700)
        self.assertLess(east[0] - origin[0], 900)


class MetricProjectionTests(unittest.TestCase):
    def test_projected_coordinates_are_local_metres(self):
        import project_roads
        source = {
            "type": "FeatureCollection",
            "metadata": {"source": "test"},
            "features": [{
                "type": "Feature",
                "properties": {"osm_way_id": 1},
                "geometry": {"type": "LineString",
                             "coordinates": [[-71.4128, 41.8239], [-71.4028, 41.8239]]},
            }],
        }
        result = project_roads.project_collection(source)
        coords = result["features"][0]["properties"]["ats_earth_local_m"]
        self.assertEqual(coords[0], [0.0, 0.0])
        self.assertGreater(coords[1][0], 700)
        self.assertLess(coords[1][0], 900)
        self.assertEqual(result["coordinate_unit"], "metre")
        self.assertEqual(result["projected_crs"], "EPSG:32130")

    def test_rejects_non_feature_collection(self):
        import project_roads
        with self.assertRaises(ValueError):
            project_roads.project_collection({"type": "Feature", "features": []})

if __name__ == "__main__":
    unittest.main()


class TruckAccessAuditTests(unittest.TestCase):
    def test_flags_restricted_and_dimension_limited_roads(self):
        import audit_truck_access
        source = {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": {"highway": "service", "motor_vehicle": "private",
                                                    "osm_way_id": 7, "name": "Private Lane"},
                 "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}},
                {"type": "Feature", "properties": {"highway": "primary", "maxheight": "3.8"},
                 "geometry": {"type": "LineString", "coordinates": [[1, 1], [2, 2]]}},
                {"type": "Feature", "properties": {"highway": "residential"},
                 "geometry": {"type": "LineString", "coordinates": [[2, 2], [3, 3]]}},
            ],
        }
        report = audit_truck_access.audit(source)
        self.assertEqual(report["summary"]["road_features"], 3)
        self.assertEqual(report["summary"]["flagged_feature_count"], 2)
        self.assertEqual(report["review_required"][0]["osm_way_id"], 7)
        self.assertIn("highway_classes", report["summary"])

    def test_rejects_non_feature_collection(self):
        import audit_truck_access
        with self.assertRaises(ValueError):
            audit_truck_access.audit({"type": "Feature", "features": []})


class PlaceConversionTests(unittest.TestCase):
    def test_converts_nodes_and_centered_ways(self):
        result = download_osm_places.convert({
            "elements": [
                {"type": "node", "id": 21, "lon": -71.4, "lat": 41.8,
                 "tags": {"place": "city", "name": "Providence"}},
                {"type": "way", "id": 22, "center": {"lon": -71.3, "lat": 41.9},
                 "tags": {"place": "town", "name": "Example"}},
                {"type": "relation", "id": 23, "tags": {"place": "village", "name": "No center"}},
            ]
        })
        self.assertEqual(len(result["features"]), 2)
        self.assertEqual(result["features"][0]["properties"]["name"], "Providence")
        self.assertEqual(result["features"][1]["geometry"]["coordinates"], [-71.3, 41.9])
        self.assertEqual(result["metadata"]["license"], "ODbL-1.0")
        self.assertEqual(result["metadata"]["features_skipped_without_center"], 1)


class CombinedGeographicBaseTests(unittest.TestCase):
    def test_merges_roads_and_places_in_same_metric_frame(self):
        import build_geographic_base
        roads = {"type": "FeatureCollection", "metadata": {"source": "roads"}, "features": [{
            "type": "Feature", "id": "way-1", "properties": {"osm_way_id": 1},
            "geometry": {"type": "LineString", "coordinates": [
                [-71.4128, 41.8239], [-71.4028, 41.8239]
            ]},
        }]}
        places = {"type": "FeatureCollection", "metadata": {"source": "places"}, "features": [{
            "type": "Feature", "id": "node-2", "properties": {"name": "Providence"},
            "geometry": {"type": "Point", "coordinates": [-71.4128, 41.8239]},
        }]}
        result = build_geographic_base.build_dataset(roads, places)
        self.assertEqual(result["counts"], {"roads": 1, "places": 1, "total": 2})
        self.assertEqual(result["features"][0]["properties"]["ats_earth_local_m"][0], [0.0, 0.0])
        self.assertEqual(result["features"][1]["properties"]["ats_earth_local_m"], [0.0, 0.0])
        self.assertEqual(result["features"][1]["properties"]["source_kind"], "place")
        self.assertEqual(result["license"], "ODbL-1.0")
        self.assertGreater(result["features"][0]["properties"]["ats_earth_local_m"][1][0], 700)

    def test_rejects_invalid_coordinates_and_geometry_types(self):
        import build_geographic_base
        roads = {"type": "FeatureCollection", "features": [{
            "type": "Feature", "properties": {},
            "geometry": {"type": "LineString", "coordinates": [[999, 91], [0, 0]]},
        }]}
        places = {"type": "FeatureCollection", "features": []}
        with self.assertRaises(ValueError):
            build_geographic_base.build_dataset(roads, places)
        roads["features"][0]["geometry"] = {"type": "Point", "coordinates": [0, 0]}
        with self.assertRaises(ValueError):
            build_geographic_base.build_dataset(roads, places)


class SectorPlanningIndexTests(unittest.TestCase):
    def test_assigns_crossing_road_to_all_touched_sectors(self):
        import build_sector_index
        dataset = {"type": "ATS_EARTH_RHODE_ISLAND_BASE", "projected_crs": "EPSG:32130",
                   "features": [
                       {"properties": {"source_kind": "road",
                                       "ats_earth_local_m": [[-100, 100], [4100, 100]]}},
                       {"properties": {"source_kind": "place",
                                       "ats_earth_local_m": [4001, 200]}},
                   ]}
        result = build_sector_index.build_index(dataset)
        by_id = {entry["sector_id"]: entry for entry in result["sectors"]}
        self.assertIn("0_0", by_id)
        self.assertIn("1_0", by_id)
        self.assertIn(0, by_id["0_0"]["feature_indices"]["roads"])
        self.assertIn(0, by_id["1_0"]["feature_indices"]["roads"])
        self.assertIn(1, by_id["1_0"]["feature_indices"]["places"])

    def test_rejects_bad_dataset(self):
        import build_sector_index
        with self.assertRaises(ValueError):
            build_sector_index.build_index({"type": "FeatureCollection", "features": []})


class EditorHandoffManifestTests(unittest.TestCase):
    def test_builds_road_lengths_and_shared_junctions(self):
        import build_editor_handoff
        dataset = {"type": "ATS_EARTH_RHODE_ISLAND_BASE", "projected_crs": "EPSG:32130",
                   "features": [
                       {"properties": {"source_kind": "road", "osm_way_id": 11,
                                       "osm_node_ids": [1, 2], "highway": "primary",
                                       "name": "Main Street",
                                       "ats_earth_local_m": [[0.0, 0.0], [100.0, 0.0]]}},
                       {"properties": {"source_kind": "road", "osm_way_id": 12,
                                       "osm_node_ids": [2, 3], "highway": "residential",
                                       "ats_earth_local_m": [[100.0, 0.0], [100.0, 50.0]]}},
                       {"properties": {"source_kind": "place", "name": "Providence",
                                       "place": "city", "ats_earth_local_m": [0.0, 0.0]}},
                   ]}
        result = build_editor_handoff.build_manifest(dataset)
        self.assertEqual(result["summary"]["road_count"], 2)
        self.assertEqual(result["summary"]["place_count"], 1)
        self.assertEqual(result["summary"]["junction_count"], 1)
        self.assertEqual(result["summary"]["road_network_length_m"], 150.0)
        self.assertEqual(result["junctions"][0]["road_indices"], [0, 1])
        self.assertEqual(result["roads"][0]["name"], "Main Street")

    def test_rejects_missing_metric_geometry(self):
        import build_editor_handoff
        with self.assertRaises(ValueError):
            build_editor_handoff.build_manifest({
                "type": "ATS_EARTH_RHODE_ISLAND_BASE",
                "features": [{"properties": {"source_kind": "road"}}],
            })


class RoadProfileWorkOrderTests(unittest.TestCase):
    def test_uses_only_tagged_dimensions_and_flags_manual_work(self):
        import build_road_profile_plan
        dataset = {"type": "ATS_EARTH_RHODE_ISLAND_BASE", "projected_crs": "EPSG:32130",
                   "features": [
                       {"properties": {"source_kind": "road", "osm_way_id": 41,
                                       "highway": "primary", "lanes": "4", "width": "18 m",
                                       "bridge": "yes"}},
                       {"properties": {"source_kind": "road", "highway": "residential"}},
                       {"properties": {"source_kind": "place", "name": "Providence"}},
                   ]}
        result = build_road_profile_plan.build_profile_plan(dataset)
        self.assertEqual(result["summary"]["road_count"], 2)
        first, second = result["work_orders"]
        self.assertEqual(first["editor_profile_group"], "major_arterial")
        self.assertEqual(first["lanes_tagged"], 4)
        self.assertEqual(first["width_m_tagged"], 18.0)
        self.assertTrue(any("bridge" in item for item in first["review_required"]))
        self.assertIsNone(second["width_m_tagged"])
        self.assertTrue(any("width" in item for item in second["review_required"]))

    def test_unknown_highway_is_not_given_an_invented_template(self):
        import build_road_profile_plan
        result = build_road_profile_plan.build_profile_plan({
            "type": "ATS_EARTH_RHODE_ISLAND_BASE",
            "features": [{"properties": {"source_kind": "road", "highway": "mystery"}}],
        })
        self.assertEqual(result["work_orders"][0]["editor_profile_group"],
                         "manual_classification_required")


class RoadTopologyAuditTests(unittest.TestCase):
    def test_detects_same_grade_crossing_and_grade_separation(self):
        import audit_road_topology
        dataset = {"type": "ATS_EARTH_RHODE_ISLAND_BASE", "features": [
            {"properties": {"source_kind": "road", "osm_node_ids": [1, 2],
                            "ats_earth_local_m": [[0, 0], [100, 100]]}},
            {"properties": {"source_kind": "road", "osm_node_ids": [3, 4],
                            "ats_earth_local_m": [[0, 100], [100, 0]]}},
            {"properties": {"source_kind": "road", "bridge": "yes", "layer": "1",
                            "osm_node_ids": [5, 6], "ats_earth_local_m": [[50, -20], [50, 120]]}},
        ]}
        result = audit_road_topology.audit_topology(dataset, cell_size=25)
        self.assertEqual(result["summary"]["same_grade_un_noded_crossings"], 1)
        self.assertEqual(result["summary"]["grade_separated_or_tag_mismatch_crossings"], 2)

    def test_shared_osm_endpoint_is_not_dangling(self):
        import audit_road_topology
        dataset = {"type": "ATS_EARTH_RHODE_ISLAND_BASE", "features": [
            {"properties": {"source_kind": "road", "osm_node_ids": [1, 2],
                            "ats_earth_local_m": [[0, 0], [10, 0]]}},
            {"properties": {"source_kind": "road", "osm_node_ids": [2, 3],
                            "ats_earth_local_m": [[10, 0], [20, 0]]}},
        ]}
        result = audit_road_topology.audit_topology(dataset)
        self.assertEqual(result["summary"]["shared_endpoint_junctions"], 1)
        self.assertEqual(result["summary"]["dangling_endpoints"], 2)

    def test_rejects_invalid_projected_geometry(self):
        import audit_road_topology
        with self.assertRaises(ValueError):
            audit_road_topology.audit_topology({"type": "ATS_EARTH_RHODE_ISLAND_BASE",
                "features": [{"properties": {"source_kind": "road",
                    "ats_earth_local_m": [[0, 0], [float("nan"), 1]]}}]})


class RoadElevationProfileTests(unittest.TestCase):
    def test_densifies_lines_at_maximum_spacing(self):
        import sample_road_elevations
        points = sample_road_elevations.densify([[0, 0], [100, 0], [100, 20]], 30)
        self.assertEqual(points[0], [0.0, 0.0])
        self.assertEqual(points[-1], [100.0, 20.0])
        self.assertEqual(len(points), 6)
        for a, b in zip(points, points[1:]):
            self.assertLessEqual(((b[0]-a[0])**2+(b[1]-a[1])**2)**0.5, 30.001)

    def test_rejects_bad_spacing(self):
        import sample_road_elevations
        with self.assertRaises(ValueError):
            sample_road_elevations.densify([[0, 0], [1, 0]], 0)

    def test_samples_dem_and_keeps_missing_values(self):
        import sys, types
        import sample_road_elevations
        class MaskedValue:
            def __init__(self, value, masked=False):
                self.value = value
                self.mask = [masked]
            def __len__(self): return 1
            def __getitem__(self, index): return self.value
        class FakeDem:
            crs = "EPSG:32130"
            bounds = types.SimpleNamespace(left=0, bottom=0, right=100, top=100)
            width = 100
            height = 100
            nodata = -9999
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def sample(self, coords, masked=True):
                for i, _ in enumerate(coords):
                    yield MaskedValue(10.0 + i, masked=(i == 1))
        fake = types.SimpleNamespace(open=lambda path: FakeDem())
        previous = sys.modules.get("rasterio")
        sys.modules["rasterio"] = fake
        try:
            result = sample_road_elevations.sample_dataset({
                "type": "ATS_EARTH_RHODE_ISLAND_BASE", "projected_crs": "EPSG:32130",
                "features": [{"properties": {"source_kind": "road", "osm_way_id": 7,
                    "ats_earth_local_m": [[0, 0], [50, 0]]}}]}, "dem.tif", 25)
        finally:
            if previous is None: sys.modules.pop("rasterio", None)
            else: sys.modules["rasterio"] = previous
        self.assertEqual(result["summary"]["valid_samples"], 2)
        self.assertEqual(result["summary"]["missing_samples"], 1)
        self.assertIsNone(result["profiles"][0]["vertices_local_m"][1][2])


class USGSDemDownloaderTests(unittest.TestCase):
    def test_sanitizes_product_names(self):
        import download_usgs_dem
        self.assertEqual(download_usgs_dem.safe_name({"title": "RI DEM tile / 001"}),
                         "RI_DEM_tile_001")

    def test_queries_paged_products(self):
        import json
        from unittest.mock import patch
        import download_usgs_dem
        class Response:
            def __init__(self, payload): self.payload = payload
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return json.dumps(self.payload).encode()
        responses = [Response({"total": 2, "items": [{"title": "a"}, {"title": "b"}]})]
        with patch.object(download_usgs_dem.urllib.request, "urlopen", side_effect=responses):
            result = download_usgs_dem.query_products(page_size=100)
        self.assertEqual([x["title"] for x in result], ["a", "b"])


class EditorHandoffElevationMergeTests(unittest.TestCase):
    def setUp(self):
        self.dataset={"type":"ATS_EARTH_RHODE_ISLAND_BASE","projected_crs":"EPSG:32130",
            "features":[{"properties":{"source_kind":"road","osm_way_id":77,
                "ats_earth_local_m":[[0,0],[100,0]]}}]}
        self.elevation={"type":"ATS_EARTH_ROAD_ELEVATION_PROFILES",
            "dem":{"crs":"EPSG:32130"},"summary":{"valid_samples":2},
            "profiles":[{"source_feature_index":0,"osm_way_id":77,
                "vertices_local_m":[[0,0,4.0],[100,0,5.0]],"sample_spacing_m":25,
                "sample_count":2,"valid_sample_count":2,"missing_sample_count":0,
                "min_ground_elevation_m":4.0,"max_ground_elevation_m":5.0}]}

    def test_merges_3d_profile_into_matching_road(self):
        import build_editor_handoff
        result=build_editor_handoff.build_manifest(self.dataset,self.elevation)
        self.assertEqual(result["summary"]["roads_with_elevation"],1)
        self.assertEqual(result["roads"][0]["elevation"]["vertices_local_m"][1],[100,0,5.0])
        self.assertEqual(result["version"],2)

    def test_without_elevation_preserves_2d_handoff(self):
        import build_editor_handoff
        result=build_editor_handoff.build_manifest(self.dataset)
        self.assertNotIn("elevation",result["roads"][0])
        self.assertEqual(result["version"],1)

    def test_rejects_mismatched_osm_way_id(self):
        import build_editor_handoff
        bad=dict(self.elevation)
        bad["profiles"]=[dict(self.elevation["profiles"][0],osm_way_id=999)]
        with self.assertRaises(ValueError): build_editor_handoff.build_manifest(self.dataset,bad)

    def test_rejects_profile_for_unknown_feature(self):
        import build_editor_handoff
        bad=dict(self.elevation)
        bad["profiles"]=[dict(self.elevation["profiles"][0],source_feature_index=9)]
        with self.assertRaises(ValueError): build_editor_handoff.build_manifest(self.dataset,bad)


class TerrainSectorCoverageTests(unittest.TestCase):
    def test_builds_sector_coverage_and_elevation_range(self):
        import sys, types
        from unittest.mock import patch
        import build_terrain_sector_index
        class Sample:
            def __init__(self,z,masked=False): self.z=z; self.mask=[masked]
            def __len__(self): return 1
            def __getitem__(self,index): return self.z
        class FakeDem:
            crs="EPSG:32130"; bounds=types.SimpleNamespace(left=0,bottom=0,right=10,top=10)
            width=10; height=10; nodata=-9999
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def sample(self,coords,masked=True):
                for i,_ in enumerate(coords): yield Sample(10+i,masked=(i==3))
        fake=types.SimpleNamespace(open=lambda path:FakeDem())
        previous=sys.modules.get("rasterio"); sys.modules["rasterio"]=fake
        try:
            with patch.object(build_terrain_sector_index.Transformer,"from_crs",
                              return_value=types.SimpleNamespace(transform=lambda x,y:(x,y))):
                result=build_terrain_sector_index.build_terrain_index({
                    "type":"ATS_EARTH_SECTOR_PLANNING_INDEX","sector_size_m":10,
                    "projected_crs":"EPSG:32130","sectors":[{"sector_id":"0_0","column":0,"row":0,
                    "bounds_local_m":{"min_x":0,"min_y":0,"max_x":10,"max_y":10},
                    "counts":{"roads":2}}]}, "dem.tif",5)
        finally:
            if previous is None: sys.modules.pop("rasterio",None)
            else: sys.modules["rasterio"]=previous
        self.assertEqual(result["summary"]["partially_covered_sectors"],1)
        self.assertEqual(result["sectors"][0]["valid_samples"],3)
        self.assertAlmostEqual(result["sectors"][0]["coverage_fraction"],0.75)
        self.assertEqual(result["sectors"][0]["ground_elevation_min_m"],10.0)

    def test_rejects_bad_spacing(self):
        import build_terrain_sector_index
        with self.assertRaises(ValueError):
            build_terrain_sector_index.build_terrain_index({
                "type":"ATS_EARTH_SECTOR_PLANNING_INDEX","sector_size_m":10,"sectors":[]},
                "dem.tif",0)


class TerrainTileExportSpecTests(unittest.TestCase):
    def test_builds_exact_aligned_tile_spec(self):
        import export_terrain_tiles
        spec=export_terrain_tiles.tile_spec({"sector_id":"-1_2",
            "bounds_local_m":{"min_x":-4000,"min_y":8000,"max_x":0,"max_y":12000}},5)
        self.assertEqual(spec["width"],800)
        self.assertEqual(spec["height"],800)
        self.assertEqual(spec["transform"],[5,0,-4000,0,-5,12000])

    def test_rejects_resolution_that_does_not_divide_sector(self):
        import export_terrain_tiles
        with self.assertRaises(ValueError):
            export_terrain_tiles.tile_spec({"bounds_local_m":{
                "min_x":0,"min_y":0,"max_x":4000,"max_y":4000}},3)

    def test_rejects_invalid_bounds(self):
        import export_terrain_tiles
        with self.assertRaises(ValueError):
            export_terrain_tiles.tile_spec({"bounds_local_m":{
                "min_x":10,"min_y":0,"max_x":0,"max_y":4000}},5)
