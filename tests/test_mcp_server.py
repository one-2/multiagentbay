import json
import unittest

from common import fixtures
import mcp_server

DATA = {"entries": fixtures()}


def rpc(method, params=None, ident=1):
    return mcp_server.handle(DATA, {"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}})


def tool(name, **args):
    reply = rpc("tools/call", {"name": name, "arguments": args})["result"]
    return json.loads(reply["content"][0]["text"]), reply["isError"]


class Mcp(unittest.TestCase):
    def test_initialize_and_list_read_only_tools(self):
        self.assertEqual(rpc("initialize")["result"]["serverInfo"]["name"], "multiagentbay")
        names = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
        self.assertEqual(names, {"search", "get_entry", "list_tags", "validate_entry"})

    def test_notification_has_no_reply(self):
        self.assertIsNone(mcp_server.handle(DATA, {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_read_tools(self):
        hit, bad = tool("search", q="testdata-evals", limit=3)
        self.assertFalse(bad)
        self.assertEqual(hit[0]["id"], "testdata-evals")
        self.assertEqual(tool("get_entry", catalog="evals", id="testdata-evals")[0]["name"], DATA["entries"]["evals"][0]["name"])
        self.assertGreaterEqual(tool("list_tags")[0][0]["count"], 1)
        self.assertTrue(tool("get_entry", catalog="evals", id="nope")[1])

    def test_validate(self):
        self.assertEqual(tool("validate_entry", catalog="evals", entry=DATA["entries"]["evals"][0])[0], {"valid": True})
        self.assertFalse(tool("validate_entry", catalog="evals", entry={})[0]["valid"])
        self.assertTrue(tool("validate_entry", catalog="guardrails", entry={})[1])

    def test_unknown(self):
        self.assertIn("error", rpc("tools/call", {"name": "propose_entry"}))
        self.assertIn("error", rpc("nope"))


if __name__ == "__main__":
    unittest.main()
