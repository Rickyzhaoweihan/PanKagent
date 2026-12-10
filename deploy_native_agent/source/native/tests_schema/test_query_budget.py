import json, tempfile, unittest
from pathlib import Path
from test_contract import PACK, Transport, query, call, select, finish
from pankagent_query.core import Agent, SchemaPack

class QueryBudget(unittest.IsolatedAsyncioTestCase):
    async def test_capped_pages_preserve_partial_and_do_not_fetch_third(self):
        class Paged(Transport):
            async def call(self, action, args):
                result = await super().call(action, args)
                if action == "query": result.update(row_count=20, truncated=True, status="partial")
                return result
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"pack.json";path.write_text(json.dumps(PACK))
            steps=[query(),call("query",{"query_id":"q1"}),call("query",{"query_id":"q1"}),select(),finish("partial")]
            t=Paged(steps,True);agent=Agent(SchemaPack(path),t)
            result=await agent.run("Give an overview")
        calls=[args for action,args in t.calls if action=="query"]
        self.assertEqual(len(calls),2)
        self.assertEqual([c["parameters"]["row_offset"] for c in calls],[0,20])
        self.assertTrue(all(c["row_cap"]==20 and c["parameters"]["row_limit"]==21 for c in calls))
        self.assertEqual(result["retrieval_status"],"partial")
        self.assertTrue(any("40-row" in e["message"] for e in result["error_records"]))

    async def test_resolver_returns_schema_interpretation_at_identity_decision(self):
        class Resolver(Transport):
            async def call(self, action, args):
                if action == "resolve": return {"candidates": [{"labels": ["Object"], "properties": {"id": "a"}}]}
                return await super().call(action, args)
        with tempfile.TemporaryDirectory() as tmp:
            data=json.loads(json.dumps(PACK));data["interpretation"]["rules"].append({"id":"identity-rule","match":{"nodes_any":["Object"]},"text":"Inspect assembly before choosing a record."})
            path=Path(tmp)/"pack.json";path.write_text(json.dumps(data))
            t=Resolver([call("resolve_entity",{"text":"Alpha","label":"Object"}),query(),select(),finish()],True)
            result=await Agent(SchemaPack(path),t).run("Inspect Alpha")
        wire=json.dumps([args for action,args in t.calls if action=="model"])
        self.assertIn("identity-rule",wire)
