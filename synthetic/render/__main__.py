"""Command line: generate, verify, describe, inspect and golden --write (design R13, R15).

There is no split, held-out or seed option. Run inside the locked synthetic environment:
    synthetic/.venv/bin/python -m synthetic.render <command>
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from synthetic import DATASET_VERSION, datasets
from synthetic.render.build import RenderError, fingerprint_key, generate, json_bytes, tier, toolchain, write_tree

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = datasets.render_golden_path(DATASET_VERSION)


def default_source(version):
    return ROOT / "output" / "synthetic" / version / "development"


def default_out(version):
    return ROOT / "output" / "synthetic" / version / "development-render"


def profile_for(version):
    """None selects the unchanged v0.1 default profile."""
    if version == datasets.DEFAULT:
        return None
    from synthetic.render.v02 import profile

    return profile()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def read_tree(out: Path):
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}


def golden_record(files, version=DATASET_VERSION):
    record = {"dataset_version": version, "tier1": {}, "tier2": {}}
    chain = json.loads(files["toolchain.json"])
    record["fingerprint"] = fingerprint_key(chain)
    record["toolchain"] = chain
    for path, data in sorted(files.items()):
        record[f"tier{tier(path, data)}"][path] = _sha(data)
    return record


def semantic_problems(files):
    """Content checks that hold on any toolchain: PDFs, plan digests, the DC08/DC09 pair."""
    from synthetic.render.checks import pdf_problems

    problems = []
    targets = json.loads(files["evaluation/targets.json"])["documents"]
    plan_map = json.loads(files["evaluation/plan-map.json"])
    locate = {}
    for batch in plan_map["batches"].values():
        token = batch["token"]
        for run in batch["runs"].values():
            for occ in run["occurrences"]:
                for doc in occ["documents"]:
                    locate[doc["document_key"]] = f"runtime/{token}/{occ['occurrence_key']}/{doc['file_name']}"
        for name in ("csv", "pdf"):
            plan_path = f"runtime/{token}/plans/{name}.json"
            if plan_path in files:
                for occ in json.loads(files[plan_path])["occurrences"]:
                    for entry in occ["files"]:
                        data = files.get(f"runtime/{token}/{occ['occurrence_key']}/{entry['file_name']}")
                        if data is None or _sha(data) != entry["sha256"] or len(data) != entry["bytes"]:
                            problems.append(f"{plan_path}: entry {entry['file_name']} does not match its file")
    for dkey, document in targets.items():
        if document["kind"] != "pdf":
            continue
        title = "Invoice" if "header" in document else "Document"
        for problem in pdf_problems(files[locate[dkey]], document, title):
            problems.append(f"{locate[dkey]}: {problem}")
    cases = plan_map["cases"]
    if "DC08" in cases:
        if files[locate[cases["DC08"]["document_key"]]] != files[locate[cases["DC09"]["document_key"]]]:
            problems.append("DC08 and DC09 PDFs are not byte-identical")
        if cases["DC08"]["occurrence_key"] == cases["DC09"]["occurrence_key"]:
            problems.append("DC08 and DC09 share an occurrence")
    if "DC79" in cases and files[locate[cases["DC79"]["document_key"]]] == files[locate[cases["DC80"]["document_key"]]]:
        problems.append("DC79 and DC80 PDFs must differ")
    return problems


def verify(out: Path, golden_path: Path = GOLDEN):
    """Returns (defects, drift). Tier 1 is exact; tier 2 is exact only on the golden fingerprint."""
    files = read_tree(out)
    golden = json.loads(golden_path.read_text())
    defects, drift = [], []
    expected = {**golden["tier1"], **golden["tier2"]}
    for path in sorted(set(expected) | set(files)):
        if path not in files:
            defects.append(f"missing {path}")
        elif path not in expected:
            defects.append(f"unexpected {path}")
    output_chain = json.loads(files["toolchain.json"]) if "toolchain.json" in files else {}
    same_toolchain = bool(output_chain) and fingerprint_key(output_chain) == golden["fingerprint"]
    for path, digest in expected.items():
        if path not in files or _sha(files[path]) == digest:
            continue
        if path in golden["tier1"] or same_toolchain:
            defects.append(f"changed {path}")
        else:
            drift.append(path)
    if "toolchain.json" in files:
        defects += semantic_problems(files)
    return defects, drift


def cmd_generate(args):
    files = generate(args.source or default_source(args.dataset), profile_for(args.dataset))
    args.out = args.out or default_out(args.dataset)
    try:
        write_tree(files, args.out)
    except FileExistsError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    print(f"wrote {len(files)} files to {args.out}")
    return 0


def cmd_verify(args):
    args.out = args.out or default_out(args.dataset)
    if not Path(args.out).is_dir():
        print(f"missing output directory {args.out}", file=sys.stderr)
        return 2
    defects, drift = verify(Path(args.out), datasets.render_golden_path(args.dataset))
    for path in drift:
        print(f"toolchain_drift {path}")
    for problem in defects:
        print(f"defect {problem}", file=sys.stderr)
    if defects:
        return 1
    note = f"; {len(drift)} tier-2 files differ by toolchain drift only" if drift else ""
    print(f"verified render output: tier 1 exact, semantic checks passed{note}")
    return 0


def cmd_describe(args):
    files = generate(args.source or default_source(args.dataset), profile_for(args.dataset))
    dataset = json.loads(files["render-dataset.json"])
    summary = {k: dataset[k] for k in ("dataset_version", "renderer_version", "source", "counts")}
    summary["toolchain"] = toolchain()
    summary["files"] = len(files)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def cmd_inspect(args):
    """PNG pages and a contact sheet for visual review; not golden-pinned and never committed."""
    from PIL import Image, ImageDraw

    from synthetic.render.checks import rasterize

    files = read_tree(Path(args.render))
    plan_map = json.loads(files["evaluation/plan-map.json"])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pages = []
    for b, batch in sorted(plan_map["batches"].items(), key=lambda item: int(item[0][2:])):
        for run in batch["runs"].values():
            for occ in run["occurrences"]:
                for doc in occ["documents"]:
                    if not doc["file_name"].endswith(".pdf"):
                        continue
                    name = f"{b}-{doc.get('for', 'doc')}-{doc.get('layout', 'S1')}-{run['path']}"
                    image = rasterize(files[f"runtime/{batch['token']}/{occ['occurrence_key']}/{doc['file_name']}"])
                    image.save(out / f"{name}.png")
                    pages.append((name, image))
    thumb_w, thumb_h, columns = 306, 396, 5
    rows = (len(pages) + columns - 1) // columns
    sheet = Image.new("L", (columns * thumb_w, rows * (thumb_h + 16)), 255)
    draw = ImageDraw.Draw(sheet)
    for index, (name, image) in enumerate(pages):
        x, y = (index % columns) * thumb_w, (index // columns) * (thumb_h + 16)
        sheet.paste(image.resize((thumb_w, thumb_h)), (x, y + 16))
        draw.text((x + 4, y + 2), name, fill=0)
    sheet.save(out / "contact-sheet.png")
    print(f"wrote {len(pages)} page images and contact-sheet.png to {out}")
    return 0


def cmd_golden(args):
    if not args.write:
        print("golden requires --write; it is a maintainer-only, reviewed update", file=sys.stderr)
        return 2
    files = generate(args.source or default_source(args.dataset), profile_for(args.dataset))
    path = datasets.render_golden_path(args.dataset)
    path.write_bytes(json_bytes(golden_record(files, args.dataset)))
    print(f"wrote golden digests for {len(files)} files to {path}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m synthetic.render", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("generate", "render the verified 017 output into an empty directory"),
        ("describe", "print versions, toolchain and counts without labels"),
        ("golden", "maintainer-only golden digest update"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--dataset", choices=datasets.NAMES, default=datasets.DEFAULT)
        command.add_argument("--source", type=Path)
        if name == "generate":
            command.add_argument("--out", type=Path)
        if name == "golden":
            command.add_argument("--write", action="store_true")
    verify_cmd = commands.add_parser("verify", help="tiered comparison with golden digests plus semantic checks")
    verify_cmd.add_argument("--dataset", choices=datasets.NAMES, default=datasets.DEFAULT)
    verify_cmd.add_argument("--out", type=Path)
    inspect_cmd = commands.add_parser("inspect", help="write PNG pages and a contact sheet for visual review")
    inspect_cmd.add_argument("--render", type=Path, default=default_out(datasets.DEFAULT))
    inspect_cmd.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    handlers = {
        "generate": cmd_generate,
        "verify": cmd_verify,
        "describe": cmd_describe,
        "inspect": cmd_inspect,
        "golden": cmd_golden,
    }
    try:
        return handlers[args.command](args)
    except RenderError as error:
        print(f"render error: {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
