"""Validate catalogue entries against catalogs/spec.json. Adapted from GlassBay scripts/entries.py."""
import datetime
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "catalogs/spec.json").read_text())
FIELDS = {"version", "catalog", "id", "name", "kind", "type", "added", "params", "base_model", "base_model_url",
          "license", "tags", "behavior", "setup", "evidence", "limitation", "links", "details"}
OPTIONAL = set(SPEC["shared"]["fields"]) | {"hidden"}  # "hidden": the one flag that takes an entry off the site
ENUMS = SPEC["shared_enums"]
STYLE = SPEC["style"]
PROTECTED = re.compile(r"`[^`\n]*`|https?://\S+|<[^>\n]*>|\{[^}\n]*\}|\]\([^)\n]*\)")
SPELL_WORD = re.compile(r"(?<![\w/.<:_`-])([A-Za-z]+)(?![\w/<>`_-]|\.(?:json|js|md|html|py|txt|yaml)\b)")
HF_ID = re.compile(r"[\w][\w.-]*/[\w.-]+")
# package/task. The entry page shows it inside a shell command, so no other character is allowed.
INSPECT_TASK = re.compile(r"[a-z0-9_]+/[a-z0-9_]+")
_RS = r'(?:unknown|".+?" <https://[A-Za-z0-9][A-Za-z0-9.-]*(?:[:/?#][^\s<>"]*)?>)'
RUN_SOURCE = re.compile(rf"harness: ({_RS}) \| version: ({_RS}) \| setup: ({_RS})")
DOCKER_IMAGE = re.compile(r"[a-z0-9][a-z0-9_./-]*:[A-Za-z0-9_.-]+@sha256:[0-9a-f]{64}")
INSPECT_REPO_TASK = re.compile(r"[A-Za-z0-9_./-]+\.py@[A-Za-z0-9_]+")


def _spelling(word):
    """Return the Australian spelling of a US word, or None."""
    low = word.lower()
    if low not in STYLE["spelling"] or (low in STYLE["lowercase_only"] and word != low):
        return None
    new = STYLE["spelling"][low]
    return new.upper() if word.isupper() else new[0].upper() + new[1:] if word[0].isupper() else new


def _outside_code(text, change):
    """Apply change to each word outside code spans, URLs, tags and link targets."""
    out, last = [], 0
    for m in PROTECTED.finditer(text):
        out.append(SPELL_WORD.sub(change, text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(SPELL_WORD.sub(change, text[last:]))
    return "".join(out)


def us_spellings(text):
    """List the US spellings in prose. See style in catalogs/spec.json."""
    found = []
    _outside_code(text, lambda m: found.append(m.group(1)) or m.group(0) if _spelling(m.group(1)) else m.group(0))
    return found


def australian(text):
    """Convert the US spellings in prose to Australian English."""
    return _outside_code(text, lambda m: _spelling(m.group(1)) or m.group(0))


PROSE = ("behavior", "setup", "evidence", "limitation")


def check_base(card):
    """base_model is a Hugging Face ID, and base_model_url links it."""
    base, url = card.get("base_model"), card.get("base_model_url")
    if base is not None and not (isinstance(base, str) and HF_ID.fullmatch(base)):
        raise ValueError("base_model must be a Hugging Face repository ID or null")
    if url != ("https://huggingface.co/" + base if base else None):
        raise ValueError("base_model_url must be the Hugging Face page of base_model, or null when base_model is null")


def check_detail(name, rule, value):
    kind = rule["type"]
    if kind == "int":
        ok = type(value) is int and value > 0
    elif kind == "number":
        ok = type(value) in (int, float) and value > 0
    elif kind == "str":
        ok = isinstance(value, str) and 0 < len(value) <= rule.get("max_len", 200)
    elif kind == "enum":
        ok = value in rule["values"]
    elif kind == "date":
        ok = isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value) is not None
        if ok:
            datetime.date.fromisoformat(value + ("-01" if len(value) == 7 else ""))
    elif kind == "list":
        ok = (isinstance(value, list) and 1 <= len(value) <= rule.get("max_items", 20)
              and all(isinstance(v, str) and 0 < len(v) <= rule.get("max_len", 100) for v in value)
              and all(v in rule["values"] for v in value if "values" in rule))
    elif kind == "eval_links":
        ok = (isinstance(value, list) and 1 <= len(value) <= rule.get("max_items", 40) and all(eval_link_ok(v) for v in value)
              and len({v.get("id") or v["name"].lower() for v in value if eval_link_ok(v)}) == len(value))
    else:
        raise ValueError(f"Unknown detail type {kind}")
    if not ok:
        raise ValueError(f"details.{name} is invalid")


def eval_link_ok(v):
    """One row of details.reports_evals: `id` (an eval entry) or `name`, a `section`, and optional `setup`, `result` and `link`."""
    if not isinstance(v, dict) or not v.keys() <= {"id", "name", "section", "setup", "result", "link"} or ("id" in v) == ("name" in v):
        return False
    return (text(v.get("section")) and all(text(v[k], 300) for k in ("setup", "result") if k in v)
            and (text(v["name"], 100) if "name" in v else isinstance(v["id"], str) and len(v["id"]) <= 100 and re.fullmatch(r"[a-z0-9][a-z0-9-]*", v["id"]) is not None)
            and ("link" not in v or (isinstance(v["link"], str) and re.fullmatch(r"https://\S{1,280}", v["link"]) is not None)))


def text(value, limit=200):
    return isinstance(value, str) and 0 < len(value) <= limit


def maybe(value, test):
    return value is None or test(value)


def is_date(value):
    try:
        datetime.date.fromisoformat(value + ("-01" if len(value) == 7 else ""))
    except (TypeError, ValueError):
        return False
    return re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value) is not None


def check_subjects(subjects):
    keys = {"name", "provider", "version", "release_date", "weights", "hf_id"}
    if not isinstance(subjects, list) or not 1 <= len(subjects) <= 100:
        raise ValueError("subjects must be a list of one to 100 objects")
    for item in subjects:
        if not isinstance(item, dict) or not {"name", "weights"} <= set(item) <= keys:
            raise ValueError(f"Each subject needs name and weights, and may use only: {sorted(keys)}")
        if not text(item["name"]) or item["weights"] not in ENUMS["subject_weights"]:
            raise ValueError("subjects.name or subjects.weights is invalid")
        for key in ("provider", "version"):
            if not maybe(item.get(key), text):
                raise ValueError(f"subjects.{key} must be a short string or null")
        if not maybe(item.get("release_date"), is_date):
            raise ValueError("subjects.release_date must be YYYY-MM or YYYY-MM-DD")
        hf_id = item.get("hf_id")
        if not maybe(hf_id, lambda v: isinstance(v, str) and HF_ID.fullmatch(v)):
            raise ValueError("subjects.hf_id must be a Hugging Face repository ID or null")
        if item["weights"] == "closed" and hf_id:
            raise ValueError("A closed model has no hf_id")


def check_swarm(swarm):
    keys = {"agents", "composition", "objectives", "roles"}
    if not isinstance(swarm, dict) or set(swarm) - keys:
        raise ValueError(f"swarm may only use: {sorted(keys)}")
    agents = swarm.get("agents")
    count = lambda v: type(v) is int and v > 0
    if not maybe(agents, lambda v: count(v) or (isinstance(v, dict) and set(v) == {"min", "max"} and count(v["min"]) and count(v["max"]) and v["min"] <= v["max"])):
        raise ValueError("swarm.agents must be a positive integer, {min, max} or null")
    for key, enum in (("composition", "swarm_composition"), ("objectives", "swarm_objectives")):
        if key in swarm and swarm[key] not in ENUMS[enum]:
            raise ValueError(f"swarm.{key} must be one of {ENUMS[enum]}")
    roles = swarm.get("roles")
    if not maybe(roles, lambda v: isinstance(v, list) and 1 <= len(v) <= 20 and all(text(r, 100) for r in v)):
        raise ValueError("swarm.roles must be a list of short strings or null")


def check_source(source):
    keys = {"authors", "organisation", "published", "publication", "evaluator", "citation"}
    if not isinstance(source, dict) or set(source) - keys:
        raise ValueError(f"source may only use: {sorted(keys)}")
    if not maybe(source.get("authors"), lambda v: isinstance(v, list) and 1 <= len(v) <= 200 and all(text(a, 100) for a in v)):
        raise ValueError("source.authors must be a list of names or null")
    if not maybe(source.get("organisation"), text):
        raise ValueError("source.organisation must be a short string or null")
    if not maybe(source.get("published"), is_date):
        raise ValueError("source.published must be a date or null")
    for key, enum in (("publication", "publication"), ("evaluator", "evaluator")):
        if key in source and source[key] not in ENUMS[enum]:
            raise ValueError(f"source.{key} must be one of {ENUMS[enum]}")
    if not maybe(source.get("citation"), lambda v: text(v, 3000)):
        raise ValueError("source.citation must be a BibTeX string or null")


def https_url(value):
    """A public HTTPS link, as for `links`."""
    if not isinstance(value, str) or not 0 < len(value) <= 300 or any(c.isspace() for c in value):
        return False
    p = urlsplit(value)
    return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password


def sourced(name, value, keys, required=()):
    """Check the shape of one platform field: an object that carries a source link."""
    if not isinstance(value, dict) or not {"source", *required} <= set(value) or set(value) - keys:
        raise ValueError(f"{name} must be an object with {sorted({'source', *required})}, and may use only: {sorted(keys)}")
    if not https_url(value["source"]):
        raise ValueError(f"{name}.source must be an https link to the page that states the value")
    if not maybe(value.get("note"), lambda v: text(v, 300)):
        raise ValueError(f"{name}.note must be a short string")


def check_built_on(items, entry):
    if not isinstance(items, list) or not 1 <= len(items) <= 10:
        raise ValueError("built_on must be a list of one to 10 objects")
    for item in items:
        sourced("built_on item", item, {"name", "entry_id", "source"}, ("name",))
        if not text(item["name"], 100):
            raise ValueError("built_on.name must be a short string")
        ref = item.get("entry_id")
        if ref is not None and not (isinstance(ref, str) and ref.count("/") == 1 and ref.split("/")[0] in SPEC["catalogs"]
                                    and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", ref.split("/")[1])):
            raise ValueError("built_on.entry_id must be <catalogue>/<id>")
        if ref == f"{entry.get('catalog')}/{entry.get('id')}":
            raise ValueError("built_on.entry_id cannot name the entry itself")
    if len({i["name"] for i in items}) != len(items):
        raise ValueError("built_on names must differ")


def check_judge(judge):
    sourced("judge", judge, {"used", "models", "separate_from_players", "main_score", "source"}, ("used",))
    if type(judge["used"]) is not bool:
        raise ValueError("judge.used must be true or false")
    if not judge["used"]:
        if set(judge) != {"used", "source"}:
            raise ValueError("an unused judge has only used and source")
        return
    models = judge.get("models")
    if not (isinstance(models, list) and 1 <= len(models) <= 10 and all(text(m) for m in models)):
        raise ValueError("judge.models must be a list of one to 10 names")
    if judge.get("separate_from_players") not in ("yes", "no", "unknown") or type(judge.get("main_score")) is not bool:
        raise ValueError("judge needs separate_from_players (yes, no, unknown) and main_score (true or false)")


def check_platform_fields(entry):
    """Check the platform fields: built_on, execution, system_type, validated_on, max_system_size and cost. A missing field is fine."""
    if "built_on" in entry:
        check_built_on(entry["built_on"], entry)
    for name in ("execution", "system_type", "validated_on"):
        if name not in entry:
            continue
        value = entry[name]
        sourced(name, value, {"values", "source", "note"}, ("values",))
        allowed = ENUMS[name]
        values = value["values"]
        if not isinstance(values, list) or not 1 <= len(values) <= len(allowed) or len(set(map(str, values))) != len(values) or not all(v in allowed for v in values):
            raise ValueError(f"{name}.values must be a list of different values from {allowed}")
        if name == "validated_on" and "none-reported" in values and len(values) > 1:
            raise ValueError("validated_on none-reported cannot combine with other values")
    if "max_system_size" in entry:
        size = entry["max_system_size"]
        sourced("max_system_size", size, {"agents", "llm_to_agent", "source", "note"}, ("agents",))
        if type(size["agents"]) is not int or size["agents"] <= 0:
            raise ValueError("max_system_size.agents must be a positive integer")
        if size.get("llm_to_agent", "unknown") not in ENUMS["llm_to_agent"]:
            raise ValueError(f"max_system_size.llm_to_agent must be one of {ENUMS['llm_to_agent']}")
    if "cost" in entry:
        cost = entry["cost"]
        sourced("cost", cost, {"text", "usd_per_run", "source"}, ("text",))
        if not text(cost["text"]):
            raise ValueError("cost.text must be a string of up to 200 characters")
        usd = cost.get("usd_per_run")
        if "usd_per_run" in cost and (type(usd) not in (int, float) or not 0 < usd < 1e9):
            raise ValueError("cost.usd_per_run must be a positive number")


def check_alphaxiv(links):
    """The AlphaXiv link has the form https://www.alphaxiv.org/abs/<arXiv ID> and matches the arXiv link under Paper."""
    match = re.fullmatch(r"https://www\.alphaxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?", links["AlphaXiv"])
    paper = re.fullmatch(r"https://arxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?", links.get("Paper", ""))
    if not match or not paper or match.group(1) != paper.group(1):
        raise ValueError("AlphaXiv must be https://www.alphaxiv.org/abs/<arXiv ID> and match the arXiv link under Paper")


def check_optional(entry, catalog):
    """Check the optional fields that a 1.0 entry may carry. A missing field is fine."""
    if "hidden" in entry:
        h = entry["hidden"]
        if not (isinstance(h, dict) and set(h) == {"date", "commit", "ran", "failed", "notes"}
                and all(isinstance(h[k], str) and h[k].strip() for k in ("date", "commit", "ran", "notes"))
                and isinstance(h["failed"], list) and h["failed"] and all(isinstance(s, str) and s.strip() for s in h["failed"])):
            raise ValueError("hidden needs date, commit, ran, failed (a list) and notes")
    if "judge" in entry:
        check_judge(entry["judge"])
    if "subjects" in entry and entry["subjects"] is not None:
        check_subjects(entry["subjects"])
    if entry.get("swarm") is not None:
        check_swarm(entry["swarm"])
        if entry["type"] != "Swarm":
            raise ValueError("swarm needs type Swarm")
    if entry.get("source") is not None:
        check_source(entry["source"])
    if not maybe(entry.get("checked"), lambda v: re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and is_date(v)):
        raise ValueError("checked must be YYYY-MM-DD or null")
    if "drafted_by" in entry and (entry["drafted_by"] != "local-model" or not entry.get("checked")):
        raise ValueError("drafted_by is local-model, on an entry with a check date")
    for key in ("license_name", "license_link"):
        if entry.get(key) is not None and (entry["license"] != "other" or not text(entry[key], 300)):
            raise ValueError(f"{key} is only for license other, as a short string")
    aliases = entry.get("aliases")
    if aliases is not None and not (isinstance(aliases, list) and 1 <= len(aliases) <= 5 and len(set(aliases)) == len(aliases)
                                    and all(text(a, 100) and a != entry["name"] for a in aliases)):
        raise ValueError("aliases must be a list of 1 to 5 different short strings, not the name")
    if entry.get("name_status") is not None and (entry["name_status"] not in ("confirmed", "best_guess") or not aliases):
        raise ValueError("name_status is confirmed or best_guess, on an entry with aliases")
    if not maybe(entry.get("new_version"), lambda v: re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", v) and v != entry["id"]):
        raise ValueError("new_version must be the ID of another entry, or null")
    check_platform_fields(entry)


def validate_entry(entry, catalog):
    """Raise ValueError if entry is not a valid entry of catalog."""
    if not isinstance(entry, dict):
        raise ValueError("An entry must be a JSON object")
    spec = SPEC["catalogs"][catalog]
    if not FIELDS <= set(entry) <= FIELDS | OPTIONAL:
        raise ValueError(f"Expected these fields: {sorted(FIELDS)}. These are optional: {sorted(OPTIONAL)}")
    check_optional(entry, catalog)
    if entry["version"] != "1.0" or entry["catalog"] != catalog:
        raise ValueError("Expected version 1.0 and the catalog of the folder")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", entry["id"]) or len(entry["id"]) > 100:
        raise ValueError("Invalid entry id")
    if entry["kind"] not in spec["kinds"]:
        raise ValueError(f"kind must be one of {sorted(spec['kinds'])}")
    if entry["type"] not in ENUMS["type"]:
        raise ValueError(f"type must be one of {ENUMS['type']}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["added"]):
        raise ValueError("added must be YYYY-MM-DD")
    datetime.date.fromisoformat(entry["added"])
    if not (entry["params"] is None or (type(entry["params"]) is int and entry["params"] > 0)):
        raise ValueError("params must be a positive integer or null")
    if not (entry["license"] is None or (isinstance(entry["license"], str) and 0 < len(entry["license"]) <= 200)):
        raise ValueError("license must be a short string or null")
    check_base(entry)
    prose = [entry[k] for k in ("name", "behavior", "setup", "evidence", "limitation")]
    if not all(isinstance(s, str) and s.strip() for s in prose) or sum(len(s.split()) for s in prose) > 200:
        raise ValueError("Entry needs name, behavior, setup, evidence and limitation within 200 words")
    us = [w for k in PROSE for w in us_spellings(entry[k])]
    if us:
        raise ValueError("Write prose in Australian English. US spellings: " + ", ".join(sorted(set(us))))
    tags = entry["tags"]
    if not isinstance(tags, list) or not 1 <= len(tags) <= 6 or not all(isinstance(t, str) and 0 < len(t) <= 50 for t in tags):
        raise ValueError("Expected one to six tags")
    links = entry["links"]
    if not links or set(links) - set(SPEC["common_links"]) - set(spec["extra_links"]):
        raise ValueError("Invalid or missing resource labels")
    if not set(links) & set(SPEC["primary_links"]):
        raise ValueError("Needs at least one primary link: " + ", ".join(SPEC["primary_links"]))
    for label, url in links.items():
        p = urlsplit(url)
        if label == "Hugging Face" and p.hostname != "huggingface.co":
            raise ValueError("Hugging Face must link to huggingface.co")
        if label == "AlphaXiv" and p.hostname != "www.alphaxiv.org":
            raise ValueError("AlphaXiv must link to www.alphaxiv.org")
        if p.scheme != "https" or not p.hostname or p.username or p.password or any(c.isspace() for c in url):
            raise ValueError("Expected public HTTPS links")
    if "AlphaXiv" in links:
        check_alphaxiv(links)
    details, rules = entry["details"], spec["fields"]
    if not isinstance(details, dict) or set(details) - set(rules):
        raise ValueError(f"details may only use: {sorted(rules)}")
    for name, rule in rules.items():
        if name in details:
            check_detail(name, rule, details[name])
        elif rule.get("required") or entry["kind"] in rule.get("required_for", ()):
            raise ValueError(f"details.{name} is required")
    if not all(INSPECT_TASK.fullmatch(t) for t in details.get("inspect_tasks", [])):
        raise ValueError("details.inspect_tasks must be package/task names, for example inspect_evals/agentdojo")
    if "inspect_commit" in details and not (re.fullmatch(r"[0-9a-f]{40}", details["inspect_commit"]) and details.get("inspect_tasks")):
        raise ValueError("details.inspect_commit must be a full 40-character commit, and needs inspect_tasks")
    if not all(DOCKER_IMAGE.fullmatch(i) for i in details.get("docker_images", [])):
        raise ValueError("details.docker_images must be name:tag@sha256:<64 hex>")
    if ("run_version" in details or "run_setup" in details or "run_source" in details) and not (
            "run_version" in details and "run_setup" in details and RUN_SOURCE.fullmatch(str(details.get("run_source", "")))):
        raise ValueError("details.run_version, run_setup and run_source go together, and run_source needs the form harness: ... | version: ... | setup: ..., each as unknown or a quote followed by its page as <https://...>")
    if "run_source" in details:
        for field, clause in zip(("harness", "run_version", "run_setup"), RUN_SOURCE.fullmatch(details["run_source"]).groups()):
            if clause == "unknown" and any(v != "unknown" for v in (details[field] if isinstance(details.get(field), list) else [details.get(field, "unknown")])):
                raise ValueError(f"details.{field} has a value, so its run_source clause cannot be unknown")
    repo = [k for k in ("inspect_repo", "inspect_repo_commit", "inspect_repo_task") if k in details]
    if repo and len(repo) != 3:
        raise ValueError("details.inspect_repo, inspect_repo_commit and inspect_repo_task go together")
    if repo and not (re.fullmatch(r"[0-9a-f]{40}", details["inspect_repo_commit"])
                     and re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", details["inspect_repo"])
                     and INSPECT_REPO_TASK.fullmatch(details["inspect_repo_task"])):
        raise ValueError("details.inspect_repo must be a GitHub URL, inspect_repo_commit 40 hex, inspect_repo_task path.py@name")
    if "docker_images" in details and not details.get("inspect_commit"):
        raise ValueError("details.docker_images needs inspect_commit")
    if "period_start" in details and "period_end" in details and details["period_start"] > details["period_end"]:
        raise ValueError("period_start is after period_end")


def entry_href(catalog, entry_id):
    """The page of one entry (entry_pages.py)."""
    return f"entry-{catalog}-{entry_id}.html"


def entries(root=ROOT, hidden=False):
    """Return {catalog: [entry, ...]} after validation. Entry files live in catalogs/<catalog>/<id>.json.

    Entries with a "hidden" field are left out. hidden=True returns those entries only."""
    out = {}
    for catalog in SPEC["catalogs"]:
        out[catalog] = []
        for path in sorted((Path(root) / "catalogs" / catalog).glob("*.json")):
            try:
                entry = json.loads(path.read_text())
                validate_entry(entry, catalog)
                if path.stem != entry["id"]:
                    raise ValueError("Entry ID must match the filename")
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{path.relative_to(root)}: {error}") from None
            out[catalog].append(entry)
    ids = {f"{c}/{e['id']}" for c, items in out.items() for e in items}
    for catalog, items in out.items():
        for entry in items:
            for item in entry.get("built_on", ()):
                if item.get("entry_id") and item["entry_id"] not in ids:
                    raise ValueError(f"catalogs/{catalog}/{entry['id']}.json: built_on.entry_id {item['entry_id']} is not an entry")
    return {catalog: [e for e in items if ("hidden" in e) == hidden] for catalog, items in out.items()}
