"""Test data: one invented entry per catalogue (tests/fixtures/), and a temporary repository root that holds them."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from entries import SPEC


def fixture(catalog):
    return json.loads((ROOT / f"tests/fixtures/testdata-{catalog}.json").read_text())


def fixtures():
    return {catalog: [fixture(catalog)] for catalog in SPEC["catalogs"]}


def make_root(case, entries=()):
    """A temporary root with catalogs/<catalog>/<id>.json for each entry. Removed when the test ends."""
    root = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, root)
    for entry in entries:
        folder = root / "catalogs" / entry["catalog"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{entry['id']}.json").write_text(json.dumps(entry))
    return root
