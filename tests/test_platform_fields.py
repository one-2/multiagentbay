"""The platform fields of an entry (issue 74): built_on, execution, system_type, validated_on, max_system_size, cost, AlphaXiv."""
import re
import copy
import json
import unittest
from html import escape

from common import ROOT, fixture, make_root
import entry_pages
import mcp_server
from build import build
from entries import entries, entry_href, validate_entry

SRC = "https://arxiv.org/abs/2401.00001"
SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> <!--FOOTER--> <b'
FIELDS = ("built_on", "execution", "system_type", "validated_on", "max_system_size", "cost")


def good():
    return {
        "built_on": [{"name": "Base platform", "source": SRC}],
        "execution": {"values": ["parallel", "distributed"], "source": SRC, "note": "Runs on 4 GPUs."},
        "system_type": {"values": ["social-network"], "source": SRC},
        "validated_on": {"values": ["human-population"], "source": SRC},
        "max_system_size": {"agents": 1000, "llm_to_agent": "1:1", "source": SRC},
        "cost": {"text": "About 5 USD for each run.", "usd_per_run": 5, "source": SRC},
    }


def env(**changes):
    made = copy.deepcopy(fixture("environments"))
    made.update(changes)
    return made


def bad_cases():
    """(field, value) pairs that the validator rejects: empty, zero, malformed, unclosed and special-token input."""
    g = good()
    yield from [("built_on", []), ("built_on", None), ("built_on", "text"), ("built_on", [{"name": "A"}]),
                ("built_on", [{"name": "", "source": SRC}]), ("built_on", [{"name": "A", "source": "http://example.com/a"}]),
                ("built_on", [{"name": "A", "source": SRC, "extra": 1}]),
                ("built_on", [{"name": "A", "source": SRC}, {"name": "A", "source": SRC}]),
                ("built_on", [{"name": "A", "source": SRC, "entry_id": "nope"}]),
                ("built_on", [{"name": "A", "source": SRC, "entry_id": "unknown/x"}]),
                ("built_on", [{"name": "A", "source": SRC, "entry_id": "environments/testdata-environments"}]),
                ("built_on", [{"name": "A", "source": "https://example.com/a b"}]),
                ("built_on", [{"name": "A", "source": "https://user:pw@example.com/a"}]),
                ("built_on", [{"name": "A", "source": "https://"}]),
                ("built_on", [{"name": "A", "source": "javascript:alert(1)"}])]
    for field in ("execution", "system_type", "validated_on"):
        ok = g[field]
        yield from [(field, {}), (field, None), (field, []), (field, {"source": SRC}),
                    (field, {"values": [], "source": SRC}), (field, {"values": "parallel", "source": SRC}),
                    (field, {"values": ["nope"], "source": SRC}), (field, {"values": [SPECIAL], "source": SRC}),
                    (field, {"values": [["x"]], "source": SRC}),
                    (field, {"values": ok["values"] * 2, "source": SRC}), (field, {"values": ok["values"]}),
                    (field, {**ok, "source": "http://example.com/a"}), (field, {**ok, "source": ""}),
                    (field, {**ok, "source": "https://example.com/<b a"}), (field, {**ok, "note": "x" * 301}),
                    (field, {**ok, "note": ""}), (field, {**ok, "extra": 1})]
    yield ("validated_on", {"values": ["none-reported", "human-population"], "source": SRC})
    yield from [("max_system_size", {}), ("max_system_size", {"source": SRC}), ("max_system_size", {"agents": 0, "source": SRC}),
                ("max_system_size", {"agents": -3, "source": SRC}), ("max_system_size", {"agents": 1.5, "source": SRC}),
                ("max_system_size", {"agents": True, "source": SRC}), ("max_system_size", {"agents": "10", "source": SRC}),
                ("max_system_size", {"agents": None, "source": SRC}), ("max_system_size", {"agents": 5}),
                ("max_system_size", {"agents": 5, "llm_to_agent": "2:1", "source": SRC}),
                ("max_system_size", {"agents": 5, "llm_to_agent": SPECIAL, "source": SRC})]
    yield from [("cost", {}), ("cost", {"source": SRC}), ("cost", {"text": "x"}), ("cost", {"text": "", "source": SRC}),
                ("cost", {"text": "x" * 201, "source": SRC}), ("cost", {"text": "x", "usd_per_run": 0, "source": SRC}),
                ("cost", {"text": "x", "usd_per_run": -1, "source": SRC}), ("cost", {"text": "x", "usd_per_run": True, "source": SRC}),
                ("cost", {"text": "x", "usd_per_run": "5", "source": SRC}), ("cost", {"text": "x", "usd_per_run": float("nan"), "source": SRC}),
                ("cost", {"text": "x", "usd_per_run": float("inf"), "source": SRC})]


class Validator(unittest.TestCase):
    def test_all_fields_are_optional_and_valid_together(self):
        validate_entry(env(), "environments")
        validate_entry(env(**good()), "environments")
        for field in FIELDS:
            validate_entry(env(**{field: good()[field]}), "environments")

    def test_an_entry_without_them_has_none(self):
        self.assertTrue(set(FIELDS).isdisjoint(env()))

    def test_each_bad_value_is_rejected(self):
        n = 0
        for field, value in bad_cases():
            with self.assertRaises(ValueError, msg=(field, value)):
                validate_entry(env(**{field: value}), "environments")
            n += 1
        self.assertGreater(n, 70)

    def test_optional_keys_may_be_left_out(self):
        validate_entry(env(max_system_size={"agents": 3, "source": SRC}, cost={"text": "x", "source": SRC}), "environments")
        validate_entry(env(validated_on={"values": ["none-reported"], "source": SRC}), "environments")

    def test_special_tokens_in_text_are_data(self):
        validate_entry(env(built_on=[{"name": SPECIAL[:100], "source": SRC}], cost={"text": SPECIAL, "source": SRC},
                           execution={"values": ["serial"], "source": SRC, "note": SPECIAL}), "environments")

    def test_alphaxiv_link(self):
        paper = {"Paper": "https://arxiv.org/abs/2401.00001v2", "Code": "https://example.com/c"}
        alpha = "https://www.alphaxiv.org/abs/2401.00001"
        validate_entry(env(links={**paper, "AlphaXiv": alpha}), "environments")
        for links in ({**paper, "AlphaXiv": "https://www.alphaxiv.org/abs/2401.00002"},
                      {"Code": "https://example.com/c", "AlphaXiv": alpha},
                      {"Paper": "https://example.com/p", "Code": "https://example.com/c", "AlphaXiv": alpha},
                      {**paper, "AlphaXiv": "https://example.com/abs/2401.00001"},
                      {**paper, "AlphaXiv": "http://www.alphaxiv.org/abs/2401.00001"},
                      {**paper, "AlphaXiv": "https://www.alphaxiv.org/abs/"},
                      {**paper, "AlphaXiv": "https://www.alphaxiv.org/abs/2401.00001 x"},
                      {**paper, "AlphaXiv": "https://www.alphaxiv.org/abs/<b"},
                      {**paper, "AlphaXiv": ""}):
            with self.assertRaises(ValueError, msg=links):
                validate_entry(env(links=links), "environments")

    def test_built_on_entry_id_must_name_an_entry(self):
        one = env(id="testdata-one", built_on=[{"name": "Two", "entry_id": "environments/testdata-two", "source": SRC}])
        two = env(id="testdata-two")
        entries(make_root(self, [one, two]))
        with self.assertRaisesRegex(ValueError, "is not an entry"):
            entries(make_root(self, [one]))


class Repository(unittest.TestCase):
    def test_entries_with_platform_fields_carry_sourced_fields(self):
        found = {e["id"]: e for e in entries()["environments"] if any(f in e for f in FIELDS)}
        self.assertLessEqual({"concordia-island", "govsim", "oasis", "agentscope", "agentsociety", "orbit", "concordia"}, set(found))
        for entry in found.values():
            if "arxiv.org/abs/" in entry["links"].get("Paper", ""):
                self.assertIn("AlphaXiv", entry["links"], entry["id"])
            for field in FIELDS:
                value = entry.get(field)
                for item in value if isinstance(value, list) else [value] if value else []:
                    self.assertTrue(item["source"].startswith("https://"), (entry["id"], field))

    def test_every_arxiv_entry_has_an_alphaxiv_link(self):
        for group in entries().values():
            for entry in group:
                if re.fullmatch(r"https://arxiv\.org/abs/\d{4}\.\d{4,5}(?:v\d+)?", entry["links"].get("Paper", "")):
                    self.assertIn("AlphaXiv", entry["links"], entry["id"])

    def test_no_local_path_in_the_spec_or_entries(self):
        for path in [ROOT / "catalogs/spec.json", *ROOT.glob("catalogs/environments/*.json")]:
            self.assertNotIn("/home/", path.read_text(), path.name)


def built(case, items):
    root = make_root(case, items)
    build(root)
    return root / "_site"


class Pages(unittest.TestCase):
    def test_block_shows_only_when_a_field_is_set(self):
        out = built(self, [env()])
        page = (out / entry_href("environments", "testdata-environments")).read_text()
        self.assertNotIn("Platform facts", page)
        out = built(self, [env(system_type={"values": ["commons", "market"], "source": SRC})])
        page = (out / entry_href("environments", "testdata-environments")).read_text()
        self.assertEqual(page.count("Platform facts"), 1)
        self.assertIn("<dt>System type</dt><dd>commons, market", page)
        self.assertNotIn("<dt>Execution</dt>", page)
        self.assertIn('<a href="https://arxiv.org/abs/2401.00001">arxiv.org</a>', page)

    def test_all_rows(self):
        other = env(id="testdata-other")
        entry = env(**{**good(), "built_on": [{"name": "Other", "entry_id": "environments/testdata-other", "source": SRC}]})
        page = (built(self, [entry, other]) / entry_href("environments", "testdata-environments")).read_text()
        for text in ("<dt>Built on</dt>", f'<a href="{entry_href("environments", "testdata-other")}">Other</a>', "<dt>Execution</dt><dd>parallel, distributed",
                     "Runs on 4 GPUs.", "<dt>Validated on</dt><dd>human population", "1,000 agents, LLM to agent ratio 1:1",
                     "About 5 USD for each run. (USD 5 per run)"):
            self.assertIn(text, page)

    def test_special_tokens_stay_text(self):
        entry = env(built_on=[{"name": SPECIAL[:100], "source": SRC + "?q=<b"}], cost={"text": SPECIAL, "source": SRC},
                    execution={"values": ["serial"], "source": SRC, "note": SPECIAL})
        page = (built(self, [entry]) / entry_href("environments", "testdata-environments")).read_text()
        self.assertNotIn("<img src=x", page)
        self.assertIn(escape(SPECIAL), page)
        self.assertEqual(page.count('<footer class="wrap">'), 1)

    def test_labels_of_the_entry_and_source_fields(self):
        entry = env(source={"authors": ["A One"], "organisation": "Test Lab", "published": "2026-01-02"})
        page = (built(self, [entry]) / entry_href("environments", "testdata-environments")).read_text()
        for text in ("<dt>Entry type</dt><dd>Swarm", "<dt>Authors</dt><dd>A One", "<dt>Institution</dt><dd>Test Lab", "<dt>Release date</dt><dd>2026-01-02"):
            self.assertIn(text, page)
        self.assertNotIn("<dt>System type</dt>", page)

    def test_zero_agents_cannot_show(self):
        self.assertEqual(entry_pages.platform_block(env()), "")


class Exports(unittest.TestCase):
    def test_json_files_and_mcp_carry_the_fields(self):
        entry = env(**good())
        out = built(self, [entry, fixture("evals")])
        both = {"catalogs.json": json.loads((out / "catalogs.json").read_text())["entries"]["environments"],
                "data/environments.json": json.loads((out / "data/environments.json").read_text())["entries"]}
        for name, group in both.items():
            self.assertEqual({f: group[0][f] for f in FIELDS}, good(), name)
        data = json.loads((out / "data/environments.json").read_text())
        self.assertIn("parallel", data["enums"]["execution"])
        plain = json.loads((out / "data/evals.json").read_text())["entries"][0]
        self.assertTrue(set(FIELDS).isdisjoint(plain))
        shown = json.loads(mcp_server.handle({"entries": {"environments": [entry]}}, {
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "get_entry", "arguments": {"catalog": "environments", "id": entry["id"]}}})["result"]["content"][0]["text"])
        self.assertEqual({f: shown[f] for f in FIELDS}, good())


if __name__ == "__main__":
    unittest.main()
