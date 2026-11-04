"""Families from business references, development overlap, runtime-input separation and leakage."""

import json

import pytest

from synthetic.build import Generator
from synthetic.heldout import catalogue as heldout_catalogue
from synthetic.heldout import checks, templates
from synthetic.heldout.plan import read_plan
from synthetic.heldout.tests.conftest import fresh_seed
from synthetic.render import build as render_build


@pytest.fixture(scope="module")
def built(dev):
    seed = fresh_seed()
    cat, private_map = heldout_catalogue.build(seed, read_plan(), dev["catalogue"])
    g = Generator(
        cat,
        split="held_out",
        reserved=dev["reserved"],
        windows=templates.WINDOWS,
        case_pattern=heldout_catalogue.CASE_PATTERN,
    )
    return {"seed": seed, "cat": cat, "map": private_map, "g": g, "files": g.generate()}


def test_families_equal_plan_and_shared_files_are_not_edges(built):
    files, g, plan = built["files"], built["g"], read_plan()
    assert checks.family_problems(files, g, plan, built["map"]) == []
    components = checks.family_components(files, g)
    assert len(components) == 15
    shared_csv = [b for b in built["cat"]["batches"] if len(b["cases"]) == 16]
    assert shared_csv and len(shared_csv[0]["occurrences"][0]["cases"]) == 16  # 16 cases, one invoices.csv


def test_planted_shared_po_line_merges_families(built):
    files = dict(built["files"])
    labels = checks.labels_of(files)
    clean = [c for c, lb in labels.items() if lb["identity"]["scenario"] == "Clean single-line"]
    donor = labels[clean[0]]["links"]["lines"]["1"]["expected"]
    target = json.loads(files[f"evaluation/labels/{clean[1]}.json"])
    target["links"]["lines"]["1"]["candidates"] = [donor]
    files[f"evaluation/labels/{clean[1]}.json"] = json.dumps(target).encode()
    assert checks.family_problems(files, built["g"], read_plan(), built["map"])


def test_no_overlap_with_development(built, dev):
    keys = []
    assert checks.overlap_problems(built["g"], built["files"], keys, dev) == []


def test_reserved_collision_is_redrawn(built, dev):
    g = built["g"]
    taken = sorted(v for v, owner in g.registry["po_number"].items())[0]
    reserved = {k: set(v) for k, v in dev["reserved"].items()}
    reserved["po_number"] = reserved.get("po_number", set()) | {taken}
    again = Generator(
        built["cat"],
        split="held_out",
        reserved=reserved,
        windows=templates.WINDOWS,
        case_pattern=heldout_catalogue.CASE_PATTERN,
    )
    again.generate()
    assert taken not in again.registry["po_number"]


def test_unrecoverable_overlap_names_only_the_class(built, dev):
    g = built["g"]
    value = sorted(g.registry["invoice_number"])[0]
    poisoned = {**dev, "registry": {**dev["registry"], "invoice_number": {value}}}
    problems = checks.overlap_problems(g, built["files"], [], poisoned)
    assert problems == ["overlap: invoice_number"]
    assert value not in " ".join(problems)


def test_permitted_vocabulary_is_shared(built, dev):
    po_rows = [
        r for p, d in built["files"].items() if p.endswith("purchase_orders.csv") for r in d.decode().splitlines()[1:]
    ]
    assert all(",USD," in r and ",EA," in r for r in po_rows)  # shared currency and unit are permitted


def test_runtime_inputs_hold_only_documents_and_plans(tree):
    runtime = tree["runtime"]
    assert runtime
    for path in runtime:
        assert path.endswith((".csv", ".pdf", ".eml", ".txt")) or "/plans/" in path, path
        assert "evaluation" not in path and "label" not in path
    plans = [p for p in runtime if "/plans/" in p]
    assert {p.rsplit("/", 1)[1] for p in plans} == {"csv.json", "pdf.json"}
    pdfs = [p for p in runtime if p.endswith("invoice.pdf")]
    assert len(pdfs) == 18


def test_runtime_inputs_do_not_leak(tree, sealed):
    seed = (sealed["root"] / "evaluator" / "seed").read_bytes()
    forbidden = [seed.hex(), *tree["ids"]["ids"]]
    assert checks.leak_scan(tree["runtime"], forbidden) == []
    planted = dict(tree["runtime"])
    planted["x/plans/csv.json"] = next(iter(tree["ids"]["ids"])).encode()
    assert checks.leak_scan(planted, forbidden)


def test_internal_identifier_collision_is_redrawn(built):
    g = Generator(
        built["cat"], split="held_out", windows=templates.WINDOWS, case_pattern=heldout_catalogue.CASE_PATTERN
    )
    g.registry.setdefault("po_number", {})
    first = g._id("po_number", "PO-", "probe/a", 5, "owner-a")
    again = g._id("po_number", "PO-", "probe/a", 5, "owner-b")  # same draw path, different owner
    assert again != first and g.registry["po_number"][again] == "owner-b"


def test_structured_rendered_and_label_splits_all_agree(tree):
    structured, rendered = tree["structured"], tree["rendered"]
    structured_labels = [json.loads(d) for r, d in structured.items() if r.startswith("evaluation/labels/")]
    rendered_labels = [json.loads(d) for r, d in rendered.items() if r.startswith("evaluation/labels/")]
    assert structured_labels and rendered_labels
    assert json.loads(structured["dataset.json"])["split"] == "held_out"
    assert json.loads(rendered["render-dataset.json"])["split"] == "held_out"
    assert {lb["identity"]["split"] for lb in structured_labels + rendered_labels} == {"held_out"}
    assert checks.split_problems(structured, rendered) == []


@pytest.mark.parametrize(
    "source, rel",
    [("structured", "dataset.json"), ("rendered", "render-dataset.json")],
)
def test_split_disagreement_in_metadata_is_a_sealing_problem(tree, source, rel):
    copies = {"structured": dict(tree["structured"]), "rendered": dict(tree["rendered"])}
    copies[source][rel] = json.dumps({**json.loads(copies[source][rel]), "split": "development"}).encode()
    assert checks.split_problems(copies["structured"], copies["rendered"]) != []


@pytest.mark.parametrize("source", ["structured", "rendered"])
def test_split_disagreement_in_any_one_label_is_a_sealing_problem(tree, source):
    for rel in (r for r in tree[source] if r.startswith("evaluation/labels/")):
        copies = {"structured": dict(tree["structured"]), "rendered": dict(tree["rendered"])}
        label = json.loads(copies[source][rel])
        label["identity"]["split"] = "development"
        copies[source][rel] = json.dumps(label).encode()
        assert checks.split_problems(copies["structured"], copies["rendered"]) != [], rel


def test_render_refuses_a_source_whose_split_differs_from_its_profile(tree):
    """The held-out structured source must not render under the development profile's name."""
    profile = render_build.Profile(name="development", verify=lambda _: ({}, {"split": "held_out"}, None))
    with pytest.raises(render_build.RenderError, match="split differs"):
        render_build.Source("unused", profile)
