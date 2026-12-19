"""Test data: one invented entry per catalogue (tests/fixtures/), and a temporary repository root that holds them and one invented card."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import suite
from entries import SPEC


def fixture(catalog):
    return json.loads((ROOT / f"tests/fixtures/testdata-{catalog}.json").read_text())


def fixtures():
    return {catalog: [fixture(catalog)] for catalog in SPEC["catalogs"]}


def card_fixture():
    """An invented card with a placeholder in each row of the eval suite."""
    suite_v = suite.load()
    empty = dict(status="placeholder", value=None, n=None, spread=None, source=None, location=None, date_read=None, checked=None, note=None)
    return {"id": "testdata-model", "model": "Testdata model", "developer": "Testdata", "release_date": empty, "weights": empty,
            "suite": {"version": suite_v["version"], "date": suite_v["date"]},
            "values": [dict(empty, row=row["id"], unit=None, sizes=[]) for row in suite_v["rows"]]}


def make_root(case, entries=()):
    """A temporary root with catalogs/<catalog>/<id>.json for each entry and cards/testdata-model.json. Removed when the test ends."""
    root = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, root)
    (root / "cards").mkdir()
    (root / "cards/testdata-model.json").write_text(json.dumps(card_fixture()))
    for entry in entries:
        folder = root / "catalogs" / entry["catalog"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{entry['id']}.json").write_text(json.dumps(entry))
    return root
