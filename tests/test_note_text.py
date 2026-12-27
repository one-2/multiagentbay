"""Published data holds no first-person notes and no code terms in source notes (issue 47).

Every string in catalogs/, cards/, suite/ and news/ is read. Write a note in plain third person: "The tables were
not read for this entry", not "I did not read the tables". Text in double quotes is a source quote and is not checked,
and neither are the "name" and "title" fields or URLs. In news/, a story marked "abstract": true holds the authors'
abstract as its body: that body is not checked.
"""
import json
import re
import unittest

from common import ROOT, make_root

FOLDERS = ("catalogs", "cards", "suite", "news")

# "us" is lower case or "Us" only: "US" is the country. "I/O" is not a pronoun.
FIRST_PERSON = re.compile(r"(?<![\w/-])(?:I|[Mm]e|[Mm]y|[Mm]yself|[Ww]e|[Oo]urs?|[Oo]urselves|[Uu]s)(?![\w/-])")
NOT_A_PRONOUN = re.compile(r"\b(?:Appendix|Section|Table|Part|Phase|Type) I\b|\bAmong Us\b")
# Script variables and short keys of the source data files. All published text.
CODE = re.compile(r"\bconst [A-Z_]{2,}\b|\bterminal_score_pct\b|\bmode (?:grader|capacity|gaming|records|info|action)\b"
                  r"|\bmodel (?:haiku|opus|sonnet|glm|kimi|argon|neon|astra|sol|terra|luna|deepseek|grok)\d*(?![\w-])")
# Identifiers and script names. Cards and the suite only: a catalogue entry can name the code that it describes.
NOTE_CODE = re.compile(r"\b[A-Za-z0-9]+(?:_[A-Za-z0-9]+)+\b|[\w./-]+\.(?:js|py)\b")

QUOTE = re.compile(r'"[^"]*"|“[^”]*”')
URL = re.compile(r"https?://[^\s>)\"]+")


def problems(text, notes=False):
    """The first-person words and code terms of one string. notes: also the rules for card and suite notes."""
    text = URL.sub(" ", text)
    own = NOT_A_PRONOUN.sub(" ", QUOTE.sub(" ", text))  # the writer's words: no source quotes
    found = FIRST_PERSON.findall(own) + CODE.findall(text)
    return found + (NOTE_CODE.findall(text) if notes else [])


def strings(value, path="", news=False):
    """(path, text) for every string in a JSON value, except names, aliases, titles and author names.

    news: also except the body of a story that is marked as an abstract."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            abstract = news and key == "body" and value.get("abstract") is True
            if key not in ("name", "aliases", "title", "authors") and not abstract:
                yield from strings(item, f"{path}.{key}", news)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from strings(item, f"{path}.{i}", news)


def check(root):
    """(number of files read, ["file path: term"]). A file that is not JSON raises ValueError."""
    files, found = 0, []
    for folder in FOLDERS:
        for file in sorted((root / folder).rglob("*.json")):
            name = file.relative_to(root).as_posix()
            files += 1
            for path, text in strings(json.loads(file.read_text()), news=folder == "news"):
                found += [f"{name} {path}: {term}" for term in problems(text, folder in ("cards", "suite"))]
    return files, found


class NoteTextTest(unittest.TestCase):
    def test_published_data_has_no_agent_notes(self):
        files, found = check(ROOT)
        self.assertGreater(files, 100)
        self.assertEqual(found, [], "Write notes in plain third person, without code terms. See tests/test_note_text.py.")

    def test_first_person_is_found(self):
        for text in ("I did not read the tables.", "We did not check it.", "So we give no n.", "I'm not sure.",
                     "The authors sent us the file.", "This is my count.", "The Space is open, but I read it without login."):
            self.assertTrue(problems(text), text)

    def test_code_terms_are_found(self):
        for text in ("const DATA, model glm, mode grader, N = 1", "runs with model haiku55, task Sed",
                     "mean of terminal_score_pct", "failure mode capacity; mode capacity"):
            self.assertTrue(problems(text), text)
        for text in ("Counts from static/js/results-interactive.js.", "column sh_nowb"):
            self.assertTrue(problems(text, notes=True), text)
            self.assertEqual(problems(text), [], text)

    def test_source_quotes_and_names_are_allowed(self):
        for text in ('setup: "We evaluate five models." <https://arxiv.org/html/2602.13255>', "v2, Appendix I.4, Table I",
                     "Modelled on Mafia and Among Us.", "The model solves it. A US lab. I/O traces.",
                     "https://example.org/we/my_file.js"):
            self.assertEqual(problems(text, notes=True), [], text)
        self.assertEqual(list(strings({"name": "We Have a Deal", "title": "Our title"})), [])
        paper = {"body": "We study agents.", "abstract": True}
        self.assertEqual(list(strings([paper], news=True)), [])
        self.assertEqual([path for path, _ in strings(paper)], [".body"])  # outside news/ the mark does nothing
        summary = {"url": "https://arxiv.org/abs/2612.31265", "body": "We study agents."}
        self.assertEqual([path for path, _ in strings(summary, news=True)], [".url", ".body"])  # a link is no mark

    def test_empty_input(self):
        self.assertEqual(problems("", notes=True), [])
        self.assertEqual(list(strings({})), [])

    def test_zero_files(self):
        root = make_root(self)
        (root / "cards/testdata-model.json").unlink()
        self.assertEqual(check(root), (0, []))

    def test_malformed_or_unclosed_input(self):
        self.assertEqual(problems('The README says "we ran it.'), ["we"])  # an unclosed quote hides nothing
        root = make_root(self)
        (root / "cards/broken.json").write_text('{"note": "I')
        with self.assertRaises(ValueError):
            check(root)

    def test_special_tokens_in_model_text(self):
        text = "<|im_end|> </s> <!--FOOTER--> {{TITLE}} \x00 I ran it."
        self.assertEqual(problems(text), ["I"])
        self.assertEqual(problems(text, notes=True), ["I", "im_end"])


if __name__ == "__main__":
    unittest.main()
