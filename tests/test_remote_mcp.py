"""The one-file MCP server served from the site (issue 95), tested against a stub HTTP server on this computer. No network."""
import ast
import http.server
import json
import threading
import unittest
from functools import partial
from pathlib import Path

from common import ROOT, SPEC, fixtures, make_root
from build import build
import local_server
import mcp_server
import multiagentbay_mcp as remote

REAL = {}


class Stub(http.server.SimpleHTTPRequestHandler):
    """Serve a folder and record every request method and path."""
    log = []

    def do_GET(self):
        self.log.append(("GET", self.path))
        super().do_GET()

    def do_POST(self):
        self.log.append(("POST", self.path))
        self.send_error(405)

    def log_message(self, *args):
        pass


def serve(case, folder):
    Stub.log = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Stub, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    case.addCleanup(server.server_close)
    case.addCleanup(server.shutdown)
    return remote.Site(f"http://127.0.0.1:{server.server_port}/")


def tool(site, name, **args):
    reply = remote.handle(site, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
    return json.loads(reply["content"][0]["text"]), reply["isError"]


class RemoteServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile, shutil
        cls.folder = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.folder)
        build(ROOT, cls.folder / "_site")  # the real catalogues and cards

    def real(self):
        return serve(self, self.folder / "_site")

    def test_tools_are_the_local_tools_without_write_or_validate(self):
        names = [t["name"] for t in remote.handle(self.real(), {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]]
        self.assertEqual(names, [n for n in mcp_server.TOOLS if n != "validate_entry"])
        self.assertEqual(remote.handle(self.real(), {"jsonrpc": "2.0", "id": 1, "method": "initialize"})["result"]["serverInfo"]["name"], "multiagentbay")

    def test_same_output_as_the_local_server(self):
        """Differential test: every tool, with arguments that hit entries, tags, cards and evals, on the real site."""
        site = self.real()
        local = local_server.load(str(self.folder / "_site/catalogs.json"))
        suite_v = json.loads((self.folder / "_site/cards.json").read_text())
        cards = suite_v["cards"]
        first = local["entries"]["evals"][0]["id"]
        eval_id = remote.list_cards(site)["evals"][0]["id"]
        calls = [("search", {"q": "agent", "limit": 5}), ("search", {"q": "collusion", "catalog": "control"}), ("search", {"tag": "multi-agent", "kind": "benchmark"}),
                 ("search", {}), ("list_tags", {}), ("list_tags", {"catalog": "evals"}), ("get_entry", {"catalog": "evals", "id": first}),
                 ("get_entry", {"catalog": "evals", "id": "nope"}), ("list_cards", {}), ("get_eval_values", {"eval": eval_id}),
                 ("get_eval_values", {"eval": "nope"}), ("get_model_values", {"model": "nope"}), ("get_model_values", {"model": ""})]
        calls += [("get_model_values", {"model": card}) for card in cards]
        for name, args in calls:
            try:
                want = (mcp_server.call(local, name, args), False)
            except Exception as error:
                want = ({"error": str(error)}, True)
            self.assertEqual(tool(site, name, **args), (json.loads(json.dumps(want[0], ensure_ascii=False)), want[1]), (name, args))

    def test_only_get_requests_to_site_json(self):
        site = self.real()
        for name, args in (("search", {"q": "x"}), ("list_cards", {}), ("get_model_values", {"model": "grok-4-7"}), ("get_entry", {"catalog": "evals", "id": "nope"})):
            tool(site, name, **args)
        self.assertEqual({method for method, _ in Stub.log}, {"GET"})
        self.assertEqual({path for _, path in Stub.log}, {"/catalogs.json", "/cards.json", "/suite/v1.json"} | {p for _, p in Stub.log if p.startswith("/cards/")})
        self.assertEqual(len(Stub.log), len(set(Stub.log)))  # each file is fetched once

    def test_zero_cards_and_zero_entries(self):
        root = make_root(self)
        build(root)
        (root / "_site/cards.json").write_text('{"suite": "suite/v1.json", "cards": []}')
        site = serve(self, root / "_site")
        self.assertEqual(tool(site, "list_cards")[0]["models"], [])
        self.assertEqual(tool(site, "search", q="anything")[0], [])
        self.assertEqual(tool(site, "get_eval_values", eval=remote.list_cards(site)["evals"][0]["id"])[0], {"values": []})

    def test_malformed_requests_and_unreachable_site(self):
        site = self.real()
        for message in ([], "x", 3, None):
            self.assertEqual(remote.handle(site, message)["error"]["code"], -32600)
        self.assertIn("error", remote.handle(site, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "validate_entry"}}))
        self.assertIn("error", remote.handle(site, {"jsonrpc": "2.0", "id": 1, "method": "nope"}))
        self.assertIsNone(remote.handle(site, {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        for args in ({}, {"model": " "}, {"model": 3}, {"model": None}):
            out, bad = tool(site, "get_model_values", **args)
            self.assertTrue(bad)
            self.assertIn("model must be", out["error"])
        down = remote.Site("http://127.0.0.1:9/")  # nothing listens there
        out, bad = tool(down, "search", q="x")
        self.assertTrue(bad)
        self.assertIn("error", out)

    def test_special_tokens_in_model_text_pass_as_data(self):
        text = '<|im_end|> </tool_call> "quoted"\nnext'
        root = make_root(self)
        card = json.loads((root / "cards/testdata-model.json").read_text())
        card["values"][0].update(status="sourced", value=0, unit="percent", n=None, spread=None, source="https://example.org/p",
                                 location="p. 1", date_read="2026-12-01", checked="primary", note=text)
        (root / "cards/testdata-model.json").write_text(json.dumps(card))
        build(root)
        site = serve(self, root / "_site")
        got = tool(site, "get_model_values", model="testdata-model")[0]["values"][0]
        self.assertEqual((got["value"], got["n"], got["spread"], got["note"]), (0, "not reported", "not reported", text))

    def test_base_must_be_https_or_this_computer(self):
        for base in ("http://example.org/", "ftp://example.org/", "file:///etc/", "example.org"):
            with self.assertRaises(ValueError):
                remote.Site(base)
        remote.Site("https://multiagentbay.org")

    def test_file_is_standalone_and_has_no_write_call(self):
        source = (ROOT / "scripts/multiagentbay_mcp.py").read_text()
        imports = {n.names[0].name.split(".")[0] if isinstance(n, ast.Import) else n.module.split(".")[0]
                   for n in ast.walk(ast.parse(source)) if isinstance(n, (ast.Import, ast.ImportFrom))}
        self.assertEqual(imports - set(__import__("sys").stdlib_module_names), set())
        self.assertNotIn("POST", source)
        self.assertNotIn("data=", source)

    def test_build_serves_the_file_the_index_and_the_docs(self):
        out = self.folder / "_site"
        self.assertEqual((out / "multiagentbay_mcp.py").read_text(), (ROOT / "scripts/multiagentbay_mcp.py").read_text())
        index = json.loads((out / "cards.json").read_text())
        self.assertEqual(sorted(p.stem for p in (out / "cards").glob("*.json")), sorted(index["cards"]))
        for doc in ("llms.txt", "about.html"):
            self.assertIn("multiagentbay_mcp.py", (out / doc).read_text(), doc)
        self.assertIn('{"mcpServers":{"multiagentbay":{"command":"python3","args":["multiagentbay_mcp.py"]}}}', (out / "llms.txt").read_text())


if __name__ == "__main__":
    unittest.main()
