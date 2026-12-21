"""The sidebar filter panels on the catalogue pages (issue 33)."""
import json
import os
import shutil
import subprocess
import unittest

from common import ROOT, SPEC, fixture, make_root

from build import build

SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--FOOTER--> <b'

# The filters that GlassBay lists for each catalogue (catalogs/spec.json on its staging branch).
# GlassBay has guardrails and mitigations. control holds both. training holds the mitigations that act in training.
MITIGATIONS = {"kind", "type", "setting", "threat", "stage", "oversight"}
GLASSBAY = {
    "evals": {"kind", "measures", "type", "modalities", "data_format", "rows", "subject", "evaluator"},
    "environments": {"kind", "type", "subject", "agents", "relationship"},
    "modelorgs": {"kind", "type", "base_model", "params"},
    "control": MITIGATIONS | {"modalities", "params", "inference", "subject", "output", "evaluator"},
    "training": MITIGATIONS,
    "incidents": {"kind", "type", "updates", "data_format", "rows", "subject"},
    "taxonomies": {"kind", "type"},
}


def entry(n, details=(), **changes):
    made = fixture("evals")
    made["id"], made["name"] = f"testdata-{n}", f"Testdata {n}"
    made["details"] = dict(made["details"], **dict(details))
    made.update(changes)
    return made


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Sidebar(unittest.TestCase):
    def run_case(self, **case):
        root = make_root(self, [fixture("evals")])
        build(root)
        done = subprocess.run(["node", str(ROOT / "tests/sidebar_check.js"), str(root / "_site")], capture_output=True,
                              text=True, timeout=30, env=dict(os.environ, SIDEBAR_CASE=json.dumps(case)))
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_empty_catalogue_has_no_panel_and_no_button(self):
        got = self.run_case(entries=[])["first"]
        self.assertEqual((got["count"], got["panels"], got["sliders"], got["buttonHidden"]),
                         ("No entries yet", {}, {"params": False, "rows": False}, True))

    def test_option_with_zero_count_is_hidden(self):
        two = [entry(1, type="Benchmark", details={"measures": "propensity"}), entry(2, type="Dataset", details={"measures": "capability"})]
        got = self.run_case(entries=two, pick=["Entry type", "type", "Benchmark"])
        self.assertEqual(sorted(got["first"]["panels"]["Measures"]), ["Any 2", "Capability 1", "Propensity 1"])
        self.assertEqual(got["picked"]["panels"]["Measures"], ["Any 1", "Propensity 1"])
        self.assertEqual((got["picked"]["count"], got["picked"]["url"]), ("1 of 2 entries", "?type=Benchmark"))

    def test_slider_shows_only_when_an_entry_has_a_value(self):
        none = entry(1, details={"rows": None})
        self.assertFalse(self.run_case(entries=[none])["first"]["sliders"]["rows"])
        some = entry(2, details={"rows": 50})
        got = self.run_case(entries=[none, some], search="?rows=0-1")["first"]
        self.assertEqual((got["sliders"]["rows"], got["count"]), (True, "1 of 2 entries"))

    def test_malformed_and_unclosed_query_values(self):
        for search in ("?rows=5-&params=x", "?type=<b&kind=(&subject=%5Bunclosed", "?q=%3C%7Cim_start%7C%3E", "?%"):
            got = self.run_case(search=search)["first"]
            # A slider value that does not parse is dropped. A text or type that matches nothing gives no result.
            self.assertEqual(got["results"], 1 if search in ("?rows=5-&params=x", "?%") else 0, search)
        got = self.run_case(status=404)["first"]
        self.assertEqual(got["count"], "Could not load the data")

    def test_special_tokens_in_model_text_stay_text(self):
        special = entry(1, name=SPECIAL, tags=[SPECIAL], details={"data_format": [SPECIAL]})
        plain = entry(2, details={"data_format": ["JSON"]})
        got = self.run_case(entries=[special, plain])["first"]
        self.assertEqual(got["results"], 2)
        self.assertEqual(len(got["panels"]["Data format"]), 3)  # Any, JSON, the special value
        self.assertTrue(any("alert(1)" in chip for chip in got["panels"]["Data format"]))
        for markup in got["markup"]:
            self.assertTrue(markup.startswith("<svg "), markup[:80])
            self.assertNotIn("alert", markup)

    def test_no_chip_shows_a_digit_as_its_icon(self):
        two = [entry(1, swarm={"agents": 3}, details={"data_format": ["3D"]}), entry(2, swarm={"agents": 30}, details={"data_format": ["Zip"]})]
        got = self.run_case(entries=two, filters=["agents", "data_format"])["first"]
        self.assertEqual(sorted(got["panels"]["Agents"]), ["2 to 5 1", "21 to 100 1", "Any 2"])
        self.assertEqual([icon for icon in got["icons"] if icon[:1].isdigit()], [])
        self.assertIn("Z", got["icons"])

    def test_platform_facets_count_values_and_unstated(self):
        src = "https://example.org/p"
        two = [entry(1, system_type={"values": ["commons", "market"], "source": src}),
               entry(2, system_type={"values": ["commons"], "source": src}), entry(3)]
        got = self.run_case(entries=two, filters=["system_type"], search="?system_type=market")["first"]
        self.assertEqual((got["count"], got["url"]), ("1 of 3 entries", "?system_type=market"))
        plain = self.run_case(entries=two, filters=["system_type"])["first"]
        self.assertEqual(sorted(plain["panels"]["System type"]), ["Any 3", "Commons 2", "Market 1", "Not stated 1"])
        none = self.run_case(entries=[entry(4)], filters=["system_type"])["first"]
        self.assertEqual(sorted(none["panels"]["System type"]), ["Any 1", "Not stated 1"])
        junk = self.run_case(entries=two, filters=["system_type"], search="?system_type=%3Cb")["first"]
        self.assertEqual(junk["results"], 3)  # a value that is no option is dropped, as for the other filters

    def test_each_catalogue_lists_the_glassbay_filters(self):
        for name, filters in GLASSBAY.items():
            self.assertEqual(filters - set(SPEC["catalogs"][name]["filters"]), set(), name)
        self.assertEqual(set(GLASSBAY), set(SPEC["catalogs"]))

    def test_pages_have_the_sidebar(self):
        root = make_root(self, [fixture("evals")])
        build(root)
        for name in GLASSBAY:
            page = (root / f"_site/{name}.html").read_text()
            for mark in ('class="sidebar needs-js"', 'id="filters-toggle"', 'id="dynamic-filters"', 'id="params-slider"', 'id="rows-slider"',
                         "data-reset", '<script defer src="params-slider.js">'):
                self.assertIn(mark, page, (name, mark))
            self.assertIn("enums", json.loads((root / f"_site/data/{name}.json").read_text()))
