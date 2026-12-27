"""Synthetic OSM-shaped fixtures test ingestion mechanics, not Hyderabad accuracy."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from resqgrid.api import app
from resqgrid.coverage import coverage_matrix, h3_runtime, spatial_cells
from resqgrid.coverage_api import registry
from resqgrid import hyderabad
from resqgrid.domain import DomainError
from resqgrid.routing import shortest_path


def raw_fixture():
    points = [(17.398, 78.474), (17.398, 78.475), (17.399, 78.475), (17.399, 78.474),
              (17.399, 78.476), (17.4, 78.476), (17.396, 78.474)]
    elements = [{"type": "node", "id": i, "lat": p[0], "lon": p[1]} for i,p in enumerate(points,1)]
    for i, nodes, tags in [
        (10, [1,2,3,4,1], {}),
        (11, [3,5], {"oneway": "-1"}),
        (12, [5,6], {"access": "private"}),
        (13, [4,6], {"oneway": "yes"}),
        (14, [1,7], {}),
        (15, [1,3], {}),
    ]:
        elements.append({"type": "way", "id": i, "nodes": nodes,
                         "tags": {"highway": "residential", **tags}})
    elements.append({"type": "relation", "id": 20, "tags": {"type": "restriction"},
                     "members": [{"type": "way", "ref": 15}]})
    return json.dumps({"osm3s": {"timestamp_osm_base": "2026-12-26T00:00:00Z"},
                       "elements": elements}).encode()


def fixture():
    return hyderabad.prepare(raw_fixture(), "2026-12-27T00:00:00Z")


class GeographicTests(unittest.TestCase):
    def test_ingestion_direction_access_restriction_clip(self):
        data = fixture()
        self.assertEqual(data, fixture())
        arcs = {(a,b): way for a,b,way in data["arcs"]}
        self.assertEqual(arcs["n5","n3"], 11)
        self.assertNotIn(("n3","n5"), arcs)
        self.assertIn(("n4","n6"), arcs)
        self.assertNotIn(("n6","n4"), arcs)
        self.assertNotIn(("n5","n6"), arcs)
        self.assertNotIn(("n1","n3"), arcs)
        self.assertNotIn("n7", data["nodes"])
        self.assertEqual(data["excluded_restriction_ways"], 1)
        self.assertEqual(len(data["raw_sha256"]), 64)

    def test_route_and_coverage_manual_fixture(self):
        world, units, initial, later = hyderabad.build(fixture())
        self.assertEqual((initial,later,world.stations), ("n1","n2",("n4","n3")))
        # 0.001 degree latitude ~111.2 m, longitude ~106.1 m, both ceil(length/8)=14s.
        self.assertAlmostEqual(hyderabad.distance_m((17.398,78.474),(17.399,78.474)),111.2,places=1)
        self.assertEqual(shortest_path(world.nodes,world.edges,"n4","n1"),(14,("n4","n1")))
        self.assertEqual(shortest_path(world.nodes,world.edges,"n3","n1")[0],28)
        self.assertIsNone(shortest_path(world.nodes,world.edges,"n6","n1"))
        metrics = coverage_matrix(world,units,0).metrics()
        self.assertEqual((metrics["covered_weight"],metrics["backup_weight"]),(5,2))
        self.assertEqual(coverage_matrix(world,units,0).metrics({"U1"})["covered_weight"],2)
        self.assertTrue(all(c["mode"] == "LOCAL_CELL" and c["boundary_m"] is None
                            for c in spatial_cells(world)))

    def test_native_index_at_source_coordinates(self):
        runtime = h3_runtime()
        if runtime["status"] != "AVAILABLE":
            if os.environ.get("RESQGRID_REQUIRE_H3") == "1":
                self.fail(str(runtime))
            self.skipTest(str(runtime))
        import h3
        world, _, _, _ = hyderabad.build(fixture())
        for cell in spatial_cells(world,"H3"):
            expected = h3.latlng_to_cell(*dict(world.geography.latlon)[cell["node"]],11)
            self.assertEqual(cell["index"],expected)
            self.assertEqual(cell["boundary_m"],[world.geography.project(*p) for p in h3.cell_to_boundary(expected)])

    def test_missing_dataset_fails_closed_and_synthetic_remains(self):
        with TemporaryDirectory() as directory, patch.object(hyderabad,"DATA",Path(directory)/"absent.json"):
            registry.clear()
            with self.assertRaises(DomainError):
                hyderabad.load()
            client = TestClient(app)
            self.assertFalse(client.get("/api/coverage-sessions/datasets/available").json()["hyderabad_available"])
            self.assertEqual(client.post("/api/coverage-sessions",json={"dataset":"HYDERABAD_OSM"}).status_code,400)
            self.assertEqual(client.post("/api/coverage-sessions",json={"index_mode":"LOCAL_CELL"}).status_code,201)

    def test_geographic_api_reserve_release_replay(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)/"test-only.json"
            path.write_text(json.dumps(fixture()),encoding="utf-8")
            with patch.object(hyderabad,"DATA",path):
                registry.clear()
                client = TestClient(app)
                def post(path, body, status=200):
                    response=client.post("/api/coverage-sessions"+path,json=body)
                    self.assertEqual(response.status_code,status,response.text)
                    return response.json()
                self.assertTrue(client.get("/api/coverage-sessions/datasets/available").json()["hyderabad_available"])
                created = post("",{"dataset":"HYDERABAD_OSM","index_mode":"LOCAL_CELL"},201)
                sid = "/"+created["session_id"]
                first = created["snapshot"]
                self.assertEqual(first["map"]["geography"]["station_provenance"],"FICTIONAL_STAGING")
                self.assertEqual(first["map"]["edges"][0]["osm_way_id"],10)
                state = post(sid+"/advance",{"expected_revision":first["revision"],"target_s":1})
                rec = post(sid+"/compare",{"expected_revision":state["revision"]})
                self.assertEqual(rec["plans"]["D"]["objective"]["total_eta_s"],16)
                state = post(sid+"/confirm",{"expected_revision":state["revision"],
                    "recommendation_id":rec["recommendation_id"],"strategy":"Dcov","key":"test",
                    "reason":"Simulated review","allow_partial":True})
                assignment = state["incidents"][0]["reservations"][0]
                state = post(sid+"/advance",{"expected_revision":state["revision"],"target_s":assignment["service_possible_s"]})
                state = post(sid+"/complete",{"expected_revision":state["revision"],
                    "assignment_id":assignment["assignment_id"],"key":"release","reason":"Simulated release","ready":True})
                self.assertEqual(state["completed"][0]["completed_s"],assignment["service_possible_s"])
                path.unlink()  # replay keeps the admitted immutable source even if the file changes
                reset = post(sid+"/reset",{"expected_revision":state["revision"]},201)
                self.assertEqual(first,reset["snapshot"])

    @unittest.skipUnless(hyderabad.DATA.is_file(),"No actual public OSM snapshot installed")
    def test_installed_snapshot(self):
        world,units,_,_ = hyderabad.load()
        self.assertTrue(world.geography)
        self.assertEqual(len(spatial_cells(world,"H3")),2)
        # Independent Floyd-Warshall costs and direct coverage cardinalities.
        distances = {(a,b): 0 if a==b else float("inf") for a in world.nodes for b in world.nodes}
        for e in world.edges:
            a,b = (world.geography.project(*dict(world.geography.latlon)[n]) for n in (e.start,e.end))
            length = ((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
            self.assertGreaterEqual(e.cost_s*hyderabad.SPEED_M_S+.15,length)
            self.assertLess((e.cost_s-1)*hyderabad.SPEED_M_S-.15,length)
            distances[e.start,e.end] = e.cost_s
        for k in world.nodes:
            for a in world.nodes:
                for b in world.nodes:
                    distances[a,b] = min(distances[a,b],distances[a,k]+distances[k,b])
        for a in world.nodes:
            for b in world.nodes:
                route = shortest_path(world.nodes,world.edges,a,b)
                self.assertEqual(distances[a,b],route[0] if route else float("inf"))
        actual = coverage_matrix(world,units,0).metrics()
        for row in actual["rows"]:
            expected = [u.unit_id for u in units if set(row["tags"])<=set(u.tags)
                        and distances[u.node,row["node"]]+u.turnout_s<=row["threshold_s"]]
            self.assertEqual(row["reachable_ids"], sorted(expected))
