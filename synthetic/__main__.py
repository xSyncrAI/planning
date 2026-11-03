"""Command line: generate, verify, describe and golden --write (design D10).

There is deliberately no split, held-out or seed option.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from synthetic import DATASET_VERSION, GENERATOR_VERSION
from synthetic.build import CatalogueError, Generator, load_catalogue, write_tree
from synthetic.writers import json_bytes

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "output" / "synthetic" / DATASET_VERSION / "development"
GOLDEN = Path(__file__).resolve().parent / "golden" / f"{DATASET_VERSION}-development.json"


def digests(out: Path):
    return {
        path.relative_to(out).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(out.rglob("*"))
        if path.is_file()
    }


def generated_files():
    catalogue = load_catalogue()
    return catalogue, Generator(catalogue).generate()


def cmd_generate(args):
    _, files = generated_files()
    try:
        write_tree(files, args.out)
    except FileExistsError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    print(f"wrote {len(files)} files to {args.out}")
    return 0


def cmd_verify(args):
    out = Path(args.out)
    if not out.is_dir():
        print(f"missing output directory {out}", file=sys.stderr)
        return 2
    golden = json.loads(GOLDEN.read_text())["files"]
    actual = digests(out)
    problems = []
    for path in sorted(set(golden) | set(actual)):
        if path not in actual:
            problems.append(f"missing {path}")
        elif path not in golden:
            problems.append(f"unexpected {path}")
        elif golden[path] != actual[path]:
            problems.append(f"changed {path}")
    dataset = json.loads((out / "dataset.json").read_text()) if (out / "dataset.json").exists() else {"files": {}}
    for path, digest in dataset["files"].items():
        if actual.get(path) != digest:
            problems.append(f"dataset.json mismatch {path}")
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"verified {len(actual)} files against golden digests")
    return 0


def cmd_describe(args):
    catalogue, files = generated_files()
    dataset = json.loads(files["dataset.json"])
    summary = {
        key: dataset[key]
        for key in ("dataset_version", "generator_version", "catalogue_digest", "seed_id", "split", "counts")
    }
    summary["files"] = len(files)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def cmd_golden(args):
    if not args.write:
        print("golden requires --write; it is a maintainer-only, reviewed update", file=sys.stderr)
        return 2
    catalogue, files = generated_files()
    golden = {
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "catalogue_digest": catalogue["digest"],
        "files": {path: hashlib.sha256(data).hexdigest() for path, data in sorted(files.items())},
    }
    GOLDEN.write_bytes(json_bytes(golden))
    print(f"wrote golden digests for {len(files)} files to {GOLDEN}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m synthetic", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="write the development dataset to an empty directory")
    generate.add_argument("--out", type=Path, default=DEFAULT_OUT)
    verify = commands.add_parser("verify", help="compare an output directory with the golden digests")
    verify.add_argument("--out", type=Path, default=DEFAULT_OUT)
    commands.add_parser("describe", help="print versions and counts without labels")
    golden = commands.add_parser("golden", help="maintainer-only golden digest update")
    golden.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    try:
        return {"generate": cmd_generate, "verify": cmd_verify, "describe": cmd_describe, "golden": cmd_golden}[
            args.command
        ](args)
    except CatalogueError as error:
        print(f"catalogue error: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
