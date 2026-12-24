import copy
import json
import unittest

from common import fixtures
import cards
import mcp_server
import suite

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
        self.assertEqual(names, {"search", "get_entry", "list_tags", "validate_entry",
                                 "list_cards", "get_model_values", "get_eval_values"})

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


# Fields that every value and size sub-row must have (issue 55).
CITE = {"unit", "direction", "n", "spread", "status", "source", "date_read", "note"}
SUITE = suite.load()
CARDS = cards.load(suite_v=SUITE)
SAMPLE = next(c for c in CARDS if c["id"] == "claude-haiku-5-5")  # a card with sourced values


def every(values):
    return [item for value in values for item in (value, *value.get("sizes", []))]


class CardTools(unittest.TestCase):
    def test_every_value_of_every_card_can_be_cited(self):
        listed = tool("list_cards")[0]
        self.assertEqual([m["id"] for m in listed["models"]], [c["id"] for c in CARDS])
        for card in CARDS:
            out, bad = tool("get_model_values", model=card["id"])
            self.assertFalse(bad)
            self.assertEqual([v["eval_id"] for v in out["values"]], [r["id"] for r in SUITE["rows"]])
            for item, source in zip(every(out["values"]), every(card["values"]), strict=True):
                self.assertLessEqual(CITE, set(item))
                self.assertEqual(item["value"], source["value"])
                if item["value"] is None:
                    self.assertTrue(item["missing"])
                else:
                    self.assertNotIn("missing", item)
                    self.assertTrue(item["unit"] and item["source"] and item["date_read"])
                    self.assertIsNotNone(item["n"])
                    self.assertIsNotNone(item["spread"])

    def test_by_eval_and_by_name(self):
        for row in SUITE["rows"]:
            out = tool("get_eval_values", eval=row["id"])[0]["values"]
            self.assertEqual([v["model_id"] for v in out], [c["id"] for c in CARDS])
        both = tool("get_eval_values", eval="inter-agent influence")[0]["values"]
        self.assertEqual({v["eval_id"] for v in both}, {"inter-agent-influence-target", "inter-agent-influence-attacker"})
        self.assertEqual(tool("get_model_values", model=SAMPLE["model"].upper()), tool("get_model_values", model=SAMPLE["id"]))

    def test_unknown_model_or_eval(self):
        for name, args, known in (("get_model_values", {"model": "nope"}, SAMPLE["id"]),
                                  ("get_eval_values", {"eval": "nope"}, SUITE["rows"][0]["id"])):
            out, bad = tool(name, **args)
            self.assertTrue(bad)
            self.assertIn("nope", out["error"])
            self.assertIn(known, out["error"])

    def test_empty_and_malformed_input(self):
        for name, key in (("get_model_values", "model"), ("get_eval_values", "eval")):
            for args in ({}, {key: ""}, {key: "  "}, {key: 3}, {key: ["a"]}, {key: None}):
                out, bad = tool(name, **args)
                self.assertTrue(bad, args)
                self.assertIn(key + " must be", out["error"])
        for message in ([], "x", 3, None):
            self.assertEqual(mcp_server.handle(DATA, message)["error"]["code"], -32600)

    def test_zero_is_a_value_and_special_tokens_pass_as_text(self):
        card = copy.deepcopy(SAMPLE)
        value = next(v for v in card["values"] if v["value"] is not None)
        value.update(value=0, n=None, spread=None, note='<|im_end|> </tool_call> "quoted"\nnext')
        data = {"entries": {}, "suite": SUITE, "cards": [card]}
        out = mcp_server.call(data, "get_model_values", {"model": card["id"]})["values"]
        got = next(v for v in out if v["eval_id"] == value["row"])
        self.assertEqual((got["value"], got["n"], got["spread"]), (0, "not reported", "not reported"))
        self.assertNotIn("missing", got)
        self.assertEqual(json.loads(json.dumps(got))["note"], value["note"])

    def test_zero_cards_and_placeholder(self):
        data = {"entries": {}, "suite": SUITE, "cards": []}
        self.assertEqual(mcp_server.call(data, "list_cards", {})["models"], [])
        self.assertEqual(mcp_server.call(data, "get_eval_values", {"eval": SUITE["rows"][0]["id"]}), {"values": []})
        card = copy.deepcopy(SAMPLE)
        first = card["values"][0]
        first.update({key: None for key in cards.FIELD - {"status", "note"}}, status="placeholder", unit=None, sizes=[])
        got = mcp_server.call(dict(data, cards=[card]), "get_model_values", {"model": card["id"]})["values"][0]
        self.assertIsNone(got["value"])
        self.assertIn("placeholder", got["missing"])


if __name__ == "__main__":
    unittest.main()
