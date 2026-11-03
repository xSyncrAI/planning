import json
from pathlib import Path

import pytest

from synthetic.build import Generator, load_catalogue
from synthetic.build import write_tree as write_017
from synthetic.render.build import generate, write_tree

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="session")
def source_dir(tmp_path_factory):
    """A fresh 017 development output, independent of any previously generated tree."""
    out = tmp_path_factory.mktemp("source") / "development"
    write_017(Generator(load_catalogue()).generate(), out)
    return out


@pytest.fixture(scope="session")
def files(source_dir):
    return generate(source_dir)


@pytest.fixture(scope="session")
def out(files, tmp_path_factory):
    path = tmp_path_factory.mktemp("render") / "development-render"
    write_tree(files, path)
    return path


@pytest.fixture(scope="session")
def J(files):
    return lambda path: json.loads(files[path])


@pytest.fixture(scope="session")
def plan_map(J):
    return J("evaluation/plan-map.json")


@pytest.fixture(scope="session")
def targets(J):
    return J("evaluation/targets.json")["documents"]


@pytest.fixture(scope="session")
def locate(plan_map):
    """document_key -> rendered file path, for every document in every render plan."""
    found = {}
    for batch in plan_map["batches"].values():
        for run in batch["runs"].values():
            for occ in run["occurrences"]:
                for doc in occ["documents"]:
                    found[doc["document_key"]] = f"runtime/{batch['token']}/{occ['occurrence_key']}/{doc['file_name']}"
    return found


@pytest.fixture(scope="session")
def source_labels(source_dir):
    return {p.stem: json.loads(p.read_text()) for p in (source_dir / "evaluation" / "labels").glob("*.json")}


@pytest.fixture(scope="session")
def source_plan_map(source_dir):
    return json.loads((source_dir / "evaluation" / "plan-map.json").read_text())
