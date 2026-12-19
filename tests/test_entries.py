import unittest

from common import SPEC, fixture, fixtures, make_root
from entries import australian, entries, validate_entry


class Entries(unittest.TestCase):
    def test_five_catalogues(self):
        self.assertEqual(list(SPEC["catalogs"]), ["evals", "environments", "incidents", "mitigations", "taxonomies"])

    def test_fixtures_are_valid(self):
        for catalog, group in fixtures().items():
            validate_entry(group[0], catalog)

    def test_repository_entries_are_valid(self):
        entries()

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
