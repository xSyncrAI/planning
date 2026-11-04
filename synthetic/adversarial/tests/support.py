"""Building and reading v0.2 for tests. Disposable seeds and temporary folders only."""

import copy
import csv
import io
import json
import secrets
import tempfile
from pathlib import Path

from synthetic import datasets
from synthetic.build import Generator, load_catalogue
from synthetic.build import write_tree as write_017
from synthetic.render import build as render_build
from synthetic.render import v02

REPO = Path(__file__).resolve().parents[3]
VERSION = datasets.CURRENT


def catalogue():
    return load_catalogue(datasets.catalogue_root(VERSION))


def build(cat=None, seed=None):
    """(generator, structured files) for a catalogue, by default the committed one."""
    generator = Generator(cat or catalogue(), seed=seed, **datasets.generator_kwargs(VERSION))
    return generator, generator.generate()


def render(cat, files):
    """Render an in-memory structured tree, so variants need no golden. Uses a temporary folder."""

    def verify(root):
        actual = {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}
        assert actual == files
        return cat, json.loads(files["dataset.json"]), None

    base = v02.profile()
    profile = render_build.Profile(
        verify=verify,
        overlay=None,
        placement=base.placement,
        spans=base.spans,
        notice=None,
        step_evidence=base.step_evidence,
        generator_kwargs=base.generator_kwargs,
        golden=datasets.golden_path(datasets.DEFAULT),  # only hashed into metadata; variants share it
        notice_targets=base.notice_targets,
        conventions=base.conventions,
    )
    with tempfile.TemporaryDirectory() as tmp:
        write_017(files, Path(tmp) / "development")
        return render_build.generate(Path(tmp) / "development", profile)


def edited(mutate):
    """A deep copy of the committed catalogue with `mutate` applied."""
    cat = copy.deepcopy(catalogue())
    mutate(cat)
    return cat


def batch_of(cat, name):
    return next(b for b in cat["batches"] if b["batch"] == name)


def case_of(cat, plan):
    return next(c for b in cat["batches"] for c in b["cases"] if c["plan_id"] == plan)


def fresh_seed():
    return secrets.token_bytes(32)


def as_json(files, path):
    return json.loads(files[path])


def labels(files):
    prefix = "evaluation/labels/"
    return {p[len(prefix) : -5]: json.loads(d) for p, d in files.items() if p.startswith(prefix) and p.count("/") == 2}


def csv_rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def batch_rows(files, name):
    """The four generated CSV tables of one batch, read from runtime files only."""
    token = as_json(files, "evaluation/plan-map.json")["batches"][name]["token"]
    tables = {}
    for path, data in files.items():
        if path.startswith(f"runtime/{token}/") and path.endswith(".csv"):
            tables[path.rsplit("/", 1)[1][:-4]] = csv_rows(data)
    return tables
