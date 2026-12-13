"""Current query versions must use their retained schema, never legacy rules."""
import json
import unittest
from pankagent_query.formatting import prepare
from unittest.mock import patch
from simple_agent.openai_formatter import format_final

class FormatterVersion(unittest.IsolatedAsyncioTestCase):
    def test_source_attribution_without_internal_labels(self):
        edge = {'method': 'ABF', 'source': 'PanKbase', 'version': '1.0'}
        result = {'schema_context': {'release': 'test'}, 'graph': {'nodes': [], 'edges': [edge]}}
        prepared = prepare('Colocalization?', result, 'test')
        body = json.loads(prepared.body)
        self.assertEqual(body['graph']['edges'], [edge])
        self.assertNotIn('evidence_id', body)
        prompt = prepared.system[0]['text']
        self.assertNotIn('[G1]', prompt)
        self.assertIn('Never use numbered graph citations', prompt)
        self.assertIn('short parenthetical reference', prompt)
        self.assertIn('name both endpoints', prompt)
        self.assertIn('source and version', prompt)
        self.assertIn('approximate Bayes factor (ABF)', prompt)

    async def test_schema_versions_use_schema_formatter(self):
        for version in ('schema-agent-v1','model-owned-v2','model-owned-v3','model-owned-v4','model-owned-v5'):
            with self.subTest(version=version), patch('pankagent_query.formatting.prepare', side_effect=ValueError('schema-route')) as prepare:
                with self.assertRaisesRegex(ValueError, '^schema-route$'):
                    await format_final('question', {'context_identity':{'prompt_version':version}}, 'release')
                prepare.assert_called_once()

    def test_formatter_drops_inventory_and_preview_before_an_explicit_observation(self):
        def read(rid, origin):
            return {"table_id": "observations", "origin": origin,
                    "response": {"records": [{"record_id": rid, "condition": "cohort-a", "value": 0}]}}
        manual = read("r1", "manual")
        result = {"schema_context": {"release": "r"}, "evidence_reads": [manual]}
        limit = len(prepare("q", result, "r").body.encode()) + 1
        result["evidence_reads"].extend([read("r2", "scoped_observation_preview"),
                                         {"response": {"tables": ["observations"]}}])
        result["linked_evidence"] = [{"metadata": "large" * 100}]
        packet = prepare("q", result, "r", max_bytes=limit)
        wire = json.loads(packet.body)
        self.assertEqual(wire["selected_object_evidence"]["evidence_reads"], [manual])
        self.assertEqual(wire["presentation_coverage"]["omitted"], {
            "evidence_reads": 2, "linked_evidence": 1, "nodes": 0, "edges": 0})
        self.assertEqual(len(result["evidence_reads"]), 3)
