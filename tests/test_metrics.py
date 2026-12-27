"""Stars, citations and related entries (issue 148)."""
import json
import os
import shutil
import subprocess
import unittest
import urllib.error
from html import escape

from common import ROOT, fixture, make_root

import catalog_list
import fetch_metrics
import metrics
from build import build
from entries import entry_href, entries

SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> <!--FOOTER--> <b'
TODAY = "2026-12-27"


def star(n):
    return {"stars": n, "source": metrics.SOURCES["stars"], "read": TODAY}


def cite(n):
    return {"citations": n, "source": metrics.SOURCES["citations"], "read": TODAY}


def entry(n, code=None, paper=None, **changes):
    made = fixture("evals")
    made["id"], made["name"] = f"testdata-{n}", f"Testdata {n}"
    links = {"Project": "https://example.org/x"}
    if code:
        links["Code"] = code
    if paper:
        links["Paper"] = f"https://arxiv.org/abs/{paper}"
    made["links"] = links
    made["details"] = {k: v for k, v in made["details"].items() if k != "harness"}
    made.update(changes)
    return made


def ref(n):
    return f"evals/testdata-{n}"


def groups_of(*items):
    return {"evals": list(items)}


class Counts(unittest.TestCase):
    def test_repo_and_paper_keys(self):
        self.assertEqual(metrics.repo_of(entry(1, code="https://github.com/Org/Repo.git")), "org/repo")
        self.assertEqual(metrics.repo_of(entry(1, code="https://github.com/Org/Repo/tree/main/sub")), "org/repo")
        self.assertIsNone(metrics.repo_of(entry(1, code="https://example.org/Org/Repo")))
        self.assertIsNone(metrics.repo_of(entry(1)))
        self.assertEqual(metrics.paper_of(entry(1, paper="2407.17789v2")), "2407.17789")
        self.assertIsNone(metrics.paper_of(entry(1)))

    def test_no_data_gives_no_values_and_no_entries_is_fine(self):
        self.assertEqual(metrics.attach({}, {"repos": {}, "papers": {}}), {})
        got = metrics.attach(groups_of(entry(1, code="https://github.com/a/b", paper="2407.17789")), {"repos": {}, "papers": {}})
        self.assertEqual(got["evals"][0]["metrics"], {"stars": None, "citations": None})  # blank, never 0
        self.assertEqual(metrics.lines(got["evals"][0]["metrics"]), [])

    def test_zero_is_a_value_and_a_shared_repo_is_counted(self):
        data = {"repos": {"a/b": star(0)}, "papers": {"2407.17789": cite(0)}}
        got = metrics.attach(groups_of(entry(1, code="https://github.com/a/b", paper="2407.17789"), entry(2, code="https://github.com/A/B")), data)["evals"]
        self.assertEqual(got[0]["metrics"]["stars"]["value"], 0)
        self.assertEqual(got[0]["metrics"]["stars"]["shared_by"], 2)
        self.assertEqual(got[0]["metrics"]["citations"]["shared_by"], 1)
        self.assertIn("the repository holds 2 entries", metrics.lines(got[1]["metrics"])[0][1])
        self.assertEqual(metrics.lines(got[1]["metrics"])[0][1][:1], "0")

    def test_malformed_data_is_rejected(self):
        for bad in ([], {"x": 1}, {"repos": {"A/B": star(1)}}, {"repos": {"a/b": {"stars": "5", "source": metrics.SOURCES["stars"], "read": TODAY}}},
                    {"repos": {"a/b": star(-1)}}, {"repos": {"a/b": {**star(1), "read": "27/12"}}}, {"papers": {"2407.17789": {**cite(1), "source": "x"}}},
                    {"repos": {"a/b": {"stars": None, "source": metrics.SOURCES["stars"], "read": TODAY}}}):
            with self.assertRaises(ValueError, msg=bad):
                metrics.check(bad)

    def test_committed_file_is_valid_and_matches_the_entries(self):
        data = metrics.load(ROOT)
        repos, papers = fetch_metrics.wanted(entries(ROOT))
        self.assertTrue(set(data["repos"]) <= set(repos) and set(data["papers"]) <= set(papers))
        self.assertTrue(data["repos"] and data["papers"])


class Folders(unittest.TestCase):
    def test_folder_links_come_from_the_link_alone(self):
        folder = lambda url: metrics.is_folder(entry(1, code=url))
        self.assertTrue(folder("https://github.com/a/b/tree/main/sub"))
        self.assertTrue(folder("https://github.com/a/b/blob/main/sub/file.md"))
        self.assertFalse(folder("https://github.com/a/b"))
        self.assertFalse(folder("https://github.com/a/b/tree/main"))
        self.assertFalse(folder("https://github.com/a/b/tree/main/"))  # no path after the branch
        self.assertFalse(folder("https://example.org/a/b/tree/main/sub"))
        self.assertFalse(metrics.is_folder(entry(1)))

    def test_folder_stars_are_flagged_and_give_no_list_line(self):
        data = {"repos": {"a/b": star(900)}, "papers": {}}
        got = metrics.attach(groups_of(entry(1, code="https://github.com/a/b"), entry(2, code="https://github.com/a/b/tree/main/x")), data)["evals"]
        self.assertFalse(got[0]["metrics"]["stars"]["folder"])
        self.assertTrue(got[1]["metrics"]["stars"]["folder"])
        self.assertEqual(got[1]["metrics"]["stars"]["value"], 900)
        self.assertEqual(len(metrics.lines(got[0]["metrics"])), 1)
        self.assertEqual(metrics.lines(got[1]["metrics"]), [])
        self.assertNotIn("Repository stars", catalog_list.item(got[1]))

    def test_special_tokens_in_a_folder_page_are_escaped(self):
        out = built(self, [entry(1, code="https://github.com/a/b/tree/main/x", name=SPECIAL)], {"repos": {"a/b": star(900)}, "papers": {}})
        page = (out / entry_href("evals", "testdata-1")).read_text()
        self.assertIn("900 <span", page)
        self.assertIn("whole repository; this entry is a folder in it", page)
        self.assertNotIn("<img src=x", page)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_script_sort_does_not_rank_a_folder(self):
        a = entry(1, code="https://github.com/a/b")
        b = entry(2, code="https://github.com/big/repo/tree/main/x")
        c = entry(3, code="https://github.com/c/d")
        data = {"repos": {"a/b": star(10), "big/repo": star(99999), "c/d": star(500)}, "papers": {}}
        out = built(self, [a, b, c], data)
        entries_json = json.loads((out / "data/evals.json").read_text())["entries"]
        got = json.loads(subprocess.run(
            ["node", str(ROOT / "tests/sidebar_check.js"), str(out)], capture_output=True, text=True, timeout=30,
            env=dict(os.environ, SIDEBAR_CASE=json.dumps({"entries": entries_json, "search": "?sort=stars"}))).stdout)["first"]
        self.assertEqual(got["order"], ["testdata-3", "testdata-1", "testdata-2"])


class Related(unittest.TestCase):
    def test_zero_and_single_entries_have_no_related(self):
        self.assertEqual(metrics.related({}), {})
        self.assertEqual(metrics.related(groups_of(entry(1, code="https://github.com/a/b"))), {})

    def test_same_repository_harness_and_built_on(self):
        src = "https://example.org/s"
        a = entry(1, code="https://github.com/a/b")
        b = entry(2, code="https://github.com/a/b/tree/main/x")
        c = entry(3)
        c["details"] = dict(c["details"], harness=["AutoGen"])
        d = entry(4, built_on=[{"name": "autogen", "source": src}])
        e = entry(5)
        e["details"] = dict(e["details"], harness=["unknown"])
        f = entry(6)
        f["details"] = dict(f["details"], harness=["unknown"])
        got = metrics.related(groups_of(a, b, c, d, e, f))
        self.assertEqual([r for r, _ in got[ref(1)]], [ref(2)])
        self.assertIn("same code repository: a/b", got[ref(1)][0][1])
        self.assertEqual([r for r, _ in got[ref(3)]], [ref(4)])
        self.assertEqual([r for r, _ in got[ref(4)]], [ref(3)])
        self.assertNotIn(ref(5), got)  # "unknown" names nothing
        self.assertNotIn(ref(6), got)

    def test_built_on_entry_id_links_both_ways_and_siblings(self):
        src = "https://example.org/s"
        base = entry(1)
        a = entry(2, built_on=[{"name": "Base", "entry_id": ref(1), "source": src}])
        b = entry(3, built_on=[{"name": "Base", "entry_id": ref(1), "source": src}])
        got = metrics.related(groups_of(base, a, b))
        self.assertEqual({r: why for r, why in got[ref(1)]}.keys(), {ref(2), ref(3)})
        self.assertIn("this entry is built on it", dict(got[ref(2)])[ref(1)])
        self.assertIn("built on this entry", dict(got[ref(1)])[ref(2)])
        self.assertTrue(any("same framework" in w or "same entry" in w for w in dict(got[ref(2)])[ref(3)]))

    def test_an_id_that_is_no_entry_is_ignored(self):
        a = entry(2, built_on=[{"name": "Gone", "entry_id": "evals/gone", "source": "https://example.org/s"}])
        self.assertEqual(metrics.related(groups_of(a)), {})

    def test_every_github_link_relates_but_only_code_gives_stars(self):
        a = entry(1, code="https://github.com/a/b")
        b = entry(2)
        b["links"] = {"Source": "https://github.com/A/B/tree/main/z", "Evaluation": "https://github.com/a/other"}
        c = entry(3)
        c["links"] = {"Paper": "https://github.com/a/b"}
        d = entry(4)
        d["links"] = {"Source": "https://example.org/a/b"}  # not GitHub
        got = metrics.related(groups_of(a, b, c, d))
        self.assertEqual({r for r, _ in got[ref(1)]}, {ref(2), ref(3)})
        self.assertEqual({r for r, _ in got[ref(2)]}, {ref(1), ref(3)})
        self.assertNotIn(ref(4), got)
        self.assertEqual(metrics.repos_of(b), ["a/b", "a/other"])
        self.assertEqual(metrics.repos_of(d), [])
        stars = metrics.attach(groups_of(a, b), {"repos": {"a/b": star(5)}, "papers": {}})["evals"]
        self.assertIsNone(stars[1]["metrics"]["stars"])  # a Source link gives no stars
        self.assertEqual(metrics.fields(b), ["repository"])

    def test_fields_for_coverage(self):
        self.assertEqual(metrics.fields(entry(1)), [])
        self.assertEqual(metrics.fields(entry(1, code="https://github.com/a/b")), ["repository"])


class Fetch(unittest.TestCase):
    def test_failed_lookup_keeps_the_old_value_and_never_writes_zero(self):
        old = {"repos": {"a/b": {**star(5), "read": "2026-01-01"}}, "papers": {"2407.17789": {**cite(9), "read": "2026-01-01"}}}
        new, report = fetch_metrics.refresh(old, ["a/b", "c/d"], ["2407.17789", "2401.00001"], TODAY,
                                            stars=lambda r: None, citations=lambda ids: {i: None for i in ids})
        self.assertEqual(new, old)  # nothing new, nothing lost, c/d and 2401.00001 stay missing
        self.assertEqual((report["stars"], report["citations"]), ([0, 2], [0, 2]))

    def test_good_lookup_updates_and_drops_keys_no_entry_names(self):
        old = {"repos": {"gone/x": star(1), "a/b": {**star(5), "read": "2026-01-01"}}, "papers": {}}
        new, report = fetch_metrics.refresh(old, ["a/b"], ["2407.17789"], TODAY, stars=lambda r: 7, citations=lambda ids: {i: 0 for i in ids})
        self.assertEqual(new, {"repos": {"a/b": star(7)}, "papers": {"2407.17789": cite(0)}})  # a real 0 is kept
        metrics.check(new)

    def test_no_entries(self):
        new, report = fetch_metrics.refresh({"repos": {}, "papers": {}}, [], [], TODAY,
                                            stars=lambda r: self.fail("no call"), citations=lambda ids: self.fail("no call"))
        self.assertEqual((new, report), ({"repos": {}, "papers": {}}, {"stars": [0, 0], "citations": [0, 0]}))

    def test_semantic_scholar_answers(self):
        class Reply:
            def __init__(self, body):
                self.body = body
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self, *a):
                return self.body

        def opener_of(*steps):
            queue = list(steps)
            def opener(request, timeout):
                step = queue.pop(0)
                if isinstance(step, Exception):
                    raise step
                return Reply(step)
            return opener

        limit = urllib.error.HTTPError("u", 429, "limited", {}, None)
        ok = json.dumps([{"citationCount": 3}, None, {"citationCount": "x"}, {"citationCount": 0}]).encode()
        ids = ["2407.17789", "2401.00001", "2401.00002", "2401.00003"]
        got = fetch_metrics.semantic_scholar(ids, sleep=lambda s: None, opener=opener_of(limit, ok))
        self.assertEqual(got, {ids[0]: 3, ids[1]: None, ids[2]: None, ids[3]: 0})
        for body in (b"not json", b"{}", b"[]", b'[{"citationCount": 1}]'):
            got = fetch_metrics.semantic_scholar(ids, sleep=lambda s: None, opener=opener_of(*[body] * 4))
            self.assertEqual(set(got.values()), {None}, body)
        got = fetch_metrics.semantic_scholar(ids, sleep=lambda s: None, opener=opener_of(*[limit] * 4))
        self.assertEqual(set(got.values()), {None})
        self.assertEqual(fetch_metrics.semantic_scholar([]), {})


def built(case, items, data=None):
    root = make_root(case, items)
    if data is not None:
        (root / "catalogs/_metrics").mkdir()
        (root / metrics.FILE).write_text(json.dumps(data))
    build(root)
    return root / "_site"


class Pages(unittest.TestCase):
    DATA = {"repos": {"a/b": star(1234)}, "papers": {"2407.17789": cite(56)}}

    def test_build_without_the_file(self):
        out = built(self, [entry(1, code="https://github.com/a/b")])
        page = (out / entry_href("evals", "testdata-1")).read_text()
        self.assertIn("no value read", page)
        self.assertNotIn("Repository stars</dt><dd>0", page)
        self.assertIsNone(json.loads((out / "catalogs.json").read_text())["entries"]["evals"][0]["metrics"]["stars"])

    def test_values_on_entry_page_list_and_json(self):
        a = entry(1, code="https://github.com/a/b", paper="2407.17789")
        b = entry(2, code="https://github.com/a/b/tree/main/x", name=SPECIAL)
        out = built(self, [a, b], self.DATA)
        page = (out / entry_href("evals", "testdata-1")).read_text()
        self.assertIn("1,234", page)
        self.assertIn("repository holds 2 entries", page)
        self.assertIn("Paper citations</dt><dd>56", page)
        self.assertIn("Stars belong to the code repository", page)
        self.assertIn(f'<a href="{entry_href("evals", "testdata-2")}">{escape(SPECIAL)}</a>', page)  # related link, escaped
        self.assertIn("same code repository: a/b", page)
        self.assertNotIn("<img src=x", page)
        listing = (out / "evals.html").read_text()
        self.assertIn("Repository stars: 1,234 (GitHub, read 2026-12-27; the repository holds 2 entries)", listing)
        self.assertIn("Paper citations: 56 (Semantic Scholar, read 2026-12-27)", listing)
        for name in ("catalogs.json", "data/evals.json"):
            doc = json.loads((out / name).read_text())
            items = doc["entries"]["evals"] if name == "catalogs.json" else doc["entries"]
            self.assertEqual(items[0]["metrics"]["stars"]["value"], 1234)
            self.assertEqual(items[0]["metrics"]["stars"]["repo"], "a/b")

    def test_a_large_group_folds_and_a_small_one_does_not(self):
        big = [entry(n, code="https://github.com/a/b") for n in range(1, 9)]
        big[0]["name"] = SPECIAL
        small = [entry(20, code="https://github.com/c/d"), entry(21, code="https://github.com/c/d")]
        out = built(self, big + small)
        page = (out / entry_href("evals", "testdata-2")).read_text()
        self.assertEqual(page.count('<details class="related-group">'), 1)
        self.assertIn("7 entries: same code repository: a/b", page)
        self.assertIn(escape(SPECIAL), page)
        self.assertNotIn("<img src=x", page)
        self.assertEqual(page.count("<li><a"), 7)
        small_page = (out / entry_href("evals", "testdata-20")).read_text()
        self.assertNotIn("related-group", small_page)
        self.assertIn("Testdata 21</a> <span", small_page)

    def test_entry_files_stay_unchanged(self):
        items = entries(ROOT)
        self.assertTrue(all("metrics" not in e for g in items.values() for e in g))

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_script_list_has_the_same_text_and_sorts_blank_last(self):
        a = entry(1, code="https://github.com/a/b")
        b = entry(2)
        c = entry(3, code="https://github.com/c/d")
        data = {"repos": {"a/b": star(10), "c/d": star(500)}, "papers": {}}
        out = built(self, [a, b, c], data)
        run = lambda search: json.loads(subprocess.run(
            ["node", str(ROOT / "tests/sidebar_check.js"), str(out)], capture_output=True, text=True, timeout=30,
            env=dict(os.environ, SIDEBAR_CASE=json.dumps({"entries": json.loads((out / "data/evals.json").read_text())["entries"], "search": search}))).stdout)["first"]
        self.assertEqual(run("")["order"], ["testdata-1", "testdata-2", "testdata-3"])
        self.assertEqual(run("?sort=stars")["order"], ["testdata-3", "testdata-1", "testdata-2"])
        self.assertEqual(run("?sort=stars")["url"], "?sort=stars")
        self.assertEqual(run("?sort=constructor")["order"], ["testdata-1", "testdata-2", "testdata-3"])
        self.assertEqual(run("?sort=citations")["order"], ["testdata-1", "testdata-2", "testdata-3"])  # no values: data order

    def test_list_item_text_matches_script_text(self):
        got = metrics.attach(groups_of(entry(1, code="https://github.com/a/b")), {"repos": {"a/b": star(1234)}, "papers": {}})["evals"][0]
        self.assertIn("Repository stars: 1,234 (GitHub, read 2026-12-27)", catalog_list.item(got))


if __name__ == "__main__":
    unittest.main()
