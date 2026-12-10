import copy, unittest
from pankgraph_results.layout import _initial_coords, _geometry_graph, refresh_saved_layout
from pankgraph_results.projection import project_evidence

class SchemaGeometry(unittest.TestCase):
    def fixture(self):
        nodes = [{"~id": "g", "~labels": ["Coding_element", "Gene", "protein_coding"], "~properties": {"name": "HLA-DRA"}, "ref": {"kind": "node", "type_id": "Gene", "id": "g"}}]
        for i in range(24):
            kind = "GO_term" if i < 5 else "Reactome_pathway"
            nodes.append({"~id": str(i), "~labels": ["Ontology", kind], "~properties": {"name": "Long pathway and antigen processing description " + str(i)}, "display_label": str(i), "ref": {"kind": "node", "type_id": kind, "id": str(i)}})
        edges = [{"~id": "e"+str(i), "~start": "g", "~end": str(i), "~type": "FUNCTION_ANNOTATION", "~properties": {}} for i in range(24)]
        return {"nodes": nodes, "edges": edges}

    def test_saved_colabel_graph_uses_metapaths_without_losing_evidence(self):
        graph = self.fixture(); before = copy.deepcopy(graph)
        old = {"status": "ready", "layout_version": "old", "combined_query_result": graph, "core_nodes": [n["~id"] for n in graph["nodes"]]}
        new = refresh_saved_layout(old)
        self.assertEqual(graph, before)
        self.assertEqual(new["combined_query_result"], graph)
        self.assertEqual(new["layout"]["engine"], "metapath_layered")
        for key in ("node_overlap_count", "edge_node_intersection_count", "edge_label_node_intersection_count"):
            self.assertEqual(new["layout"]["metrics"][key], 0)
        self.assertEqual(len(new["edge_routes"]), 24)
        self.assertEqual(len(new["layout"]["metapath_details"]["metapaths"]), 2)

    def test_name_width_and_schema_ref_survive_projection(self):
        projected = project_evidence(self.fixture())["combined_query_result"]
        self.assertEqual(_geometry_graph(projected)["nodes"][-1]["~labels"], ["Gene"])
        self.assertGreater(_initial_coords(projected, ["g"])["0"]["width"] / 3, 170)
        bad = {"nodes": [{"~labels": ["Gene", "protein_coding"], "ref": {"kind": "node", "type_id": "Cell"}}]}
        self.assertEqual(_geometry_graph(bad), bad)
