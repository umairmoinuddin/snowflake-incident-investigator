import unittest
import json
from unittest.mock import patch
from investigator import Investigation, snapshot
import agent


class Tools(unittest.IsolatedAsyncioTestCase):
    async def test_scope(self):
        case = Investigation(snapshot()["orders"])
        opts = agent.options(case, ".")
        self.assertEqual(opts.tools, [])
        self.assertTrue(opts.strict_mcp_config)
        self.assertEqual(
            opts.allowed_tools, ["mcp__incident__freshness", "mcp__incident__quality"]
        )
        for t in agent.tools_for(case):
            with self.assertRaises(ValueError):
                await t.handler({"incident": "stock"})
            result = await t.handler({})
            self.assertEqual(
                json.loads(result["content"][0]["text"]), case.evidence[t.name]
            )

    async def test_tool_backed_response(self):
        case = Investigation(snapshot()["orders"])

        async def scripted(**kwargs):
            async for _ in kwargs["prompt"]:
                for t in agent.tools_for(case):
                    await t.handler({})
            yield agent.ResultMessage(
                "success", 1, 1, False, 2, "test", result="REPORT"
            )

        with patch.object(agent, "query", scripted):
            self.assertEqual((await agent.investigate(case))["route"], "REPORT")

    async def test_transport_failure(self):
        async def broken(**kwargs):
            raise TimeoutError("private details")
            yield

        with patch.object(agent, "query", broken):
            report = await agent.investigate(Investigation(snapshot()["stock"]))
            self.assertEqual(report["route"], "REVIEW")
            self.assertNotIn("private details", str(report))

    async def test_cost_includes_unsuccessful_attempts(self):
        from evaluation import live

        async def scripted(case):
            case.read("quality")
            case.read("freshness")
            case.usage = {"cost_usd": 0.02}
            return case.conclude("REPORT")

        result = await live(2, scripted)
        self.assertEqual(result["successes"], 1)
        self.assertEqual(result["cost_per_success_usd"], 0.04)

    async def test_failed_review_is_not_a_success(self):
        from evaluation import live

        async def scripted(case):
            return dict(case.conclude(None), failure="Timeout")

        result = await live(6, scripted)
        self.assertEqual(result["successes"], 0)
        self.assertEqual(result["completed"], 1)
        self.assertIsNone(result["total_usd"])
