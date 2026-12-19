import re
import unittest

from common import SPEC, fixture, fixtures, make_root
from entries import australian, entries, validate_entry

MA_KINDS = next(g["kinds"] for g in SPEC["catalogs"]["evals"]["kind_groups"] if g["name"] == "Multi-agent risks")


def is_multi_agent(entry):
    """The selection rule in README.md. Structured fields only."""
    values = [v for value in entry.get("details", {}).values() for v in (value if isinstance(value, list) else [value])]
    return (entry.get("type") == "Swarm"
            or (entry.get("catalog") == "evals" and entry.get("kind") in MA_KINDS)
            or any(re.search("multi-agent|agent swarm|collusion", tag.lower()) for tag in entry.get("tags", []))
            or "multi-agent" in values or "collusion" in values)


class Entries(unittest.TestCase):
    def test_seven_catalogues_and_their_headings(self):
        self.assertEqual({c: s["title"] for c, s in SPEC["catalogs"].items()},
                         {"evals": "Evaluations", "environments": "Environments", "modelorgs": "Model organisms", "control": "Control",
                          "training": "Training", "incidents": "Datasets", "taxonomies": "Taxonomies"})

    def test_stage_decides_control_or_training(self):
        for catalog, stages in (("control", ("runtime", "post-hoc")), ("training", ("training",))):
            entry = {**fixture("training"), "catalog": catalog, "kind": "monitor"}
            for stage in ("training", "pre-deployment", "runtime", "post-hoc"):
                changed = {**entry, "details": {**entry["details"], "stage": stage}}
                if stage in stages:
                    validate_entry(changed, catalog)
                else:
                    with self.assertRaisesRegex(ValueError, "details.stage", msg=(catalog, stage)):
                        validate_entry(changed, catalog)

    def test_control_fields_depend_on_the_kind(self):
        guard = fixture("control")
        for field in ("deployment", "output", "modalities"):
            with self.assertRaisesRegex(ValueError, f"details.{field} is required"):
                validate_entry({**guard, "details": {k: v for k, v in guard["details"].items() if k != field}}, "control")
        with self.assertRaisesRegex(ValueError, "details.threat is required"):
            validate_entry({**guard, "kind": "monitor"}, "control")
        for empty in ({}, None):
            with self.assertRaises((ValueError, TypeError)):
                validate_entry({**guard, "details": empty}, "control")

    def test_fixtures_are_valid(self):
        for catalog, group in fixtures().items():
            validate_entry(group[0], catalog)

    def test_repository_entries_are_valid(self):
        entries()

    def test_every_entry_is_multi_agent(self):
        self.assertEqual([e["id"] for group in entries().values() for e in group if not is_multi_agent(e)], [])

    def test_rule_rejects_empty_and_passing_mentions(self):
        self.assertFalse(is_multi_agent({}))
        self.assertFalse(is_multi_agent({"tags": [], "details": {}, "evidence": "Rises in multi-agent systems."}))

    def test_empty_input(self):
        for bad in ({}, [], "", None):
            with self.assertRaises(ValueError):
                validate_entry(bad, "evals")

    def test_no_files_gives_empty_groups(self):
        self.assertEqual(entries(make_root(self)), {c: [] for c in SPEC["catalogs"]})

    def test_malformed_file_names_the_file(self):
        root = make_root(self, [fixture("evals")])
        (root / "catalogs/evals/testdata-evals.json").write_text('{"id": "unclosed')
        with self.assertRaisesRegex(ValueError, "testdata-evals.json"):
            entries(root)

    def test_filename_must_match_id(self):
        root = make_root(self, [fixture("evals")])
        (root / "catalogs/evals/testdata-evals.json").rename(root / "catalogs/evals/other.json")
        with self.assertRaisesRegex(ValueError, "match the filename"):
            entries(root)

    def test_bad_values(self):
        good = fixture("evals")
        for change in ({"kind": "nope"}, {"links": {}}, {"links": {"Code": "javascript:alert(1)"}}, {"tier": "candidate"}, {"params": 0}):
            with self.assertRaises(ValueError, msg=change):
                validate_entry({**good, **change}, "evals")

    def test_australian_spelling(self):
        self.assertEqual(australian("behavior `behavior`"), "behaviour `behavior`")


if __name__ == "__main__":
    unittest.main()
