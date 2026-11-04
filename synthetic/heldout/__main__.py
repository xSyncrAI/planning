"""Held-out sealing tool (xSyncrAI-019): init, seal, verify, describe.

The story owner runs `init` and `seal` with a private root outside the checkout. Output is limited
to counts, the commitment and status: never a seed, value, label, mapping or private path.
Run in the locked synthetic environment: synthetic/.venv/bin/python -m synthetic.heldout <command>
"""

import argparse
import json
import sys
from pathlib import Path

from synthetic.heldout import seal as sealing
from synthetic.heldout.plan import read_plan


def _root(args):
    return Path(args.private_root).expanduser() if args.private_root else sealing.default_root(args.version)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m synthetic.heldout", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("init", "create the owner-only private root and a new random seed"),
        ("seal", "generate, check and seal the held-out cohort into the private root"),
        ("verify", "check the private root against its seal and the public commitment"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("--version", required=True, help="sealed version, e.g. v0.1-heldout-1")
        command.add_argument("--private-root", help="defaults to ~/.xsyncrai/private/heldout/<version>")
        if name == "seal":
            command.add_argument("--publish", action="store_true", help="write the public commitment record")
    commands.add_parser("describe", help="print the public plan counts")
    args = parser.parse_args(argv)
    try:
        if args.command == "describe":
            print(json.dumps(sealing.plan_counts(read_plan()), indent=2, sort_keys=True))
            return 0
        root = _root(args)
        if args.command == "init":
            sealing.init(root)
            print("initialized private root with a new 32-byte seed (owner-only permissions)")
            return 0
        if args.command == "seal":
            record = sealing.seal(root, args.version, publish=args.publish)
            counts = record["plan_counts"]
            print(
                f"sealed {record['sealed_version']}: {counts['cases']} cases, {counts['families']} families, "
                f"{counts['batches']} batches, {counts['path_runs']} path runs, {counts['action_steps']} steps"
            )
            print(f"commitment {record['commitment']}")
            if args.publish:
                print(f"public record written to synthetic/heldout/commitments/{record['sealed_version']}.json")
            return 0
        record_path = sealing.COMMITMENTS / f"{args.version}.json"
        if not record_path.exists():
            print("no public commitment for this version", file=sys.stderr)
            return 2
        problems = sealing.verify(root, json.loads(record_path.read_text()))
        for problem in problems:
            print(problem, file=sys.stderr)
        if problems:
            return 1
        print(f"verified {args.version}: files match the seal and the seal matches the public commitment")
        return 0
    except sealing.SealError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
