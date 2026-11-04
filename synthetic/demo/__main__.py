"""Command line used by scripts/demo.sh. There is deliberately no dataset, split or generation option."""

import argparse
import sys

from synthetic.demo import prepare


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m synthetic.demo", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stage = commands.add_parser("stage", help="fresh build, verification, allowlisted copy and scan")
    stage.add_argument("--staging", required=True)
    check = commands.add_parser("check-output", help="refuse an output folder this tool did not write")
    check.add_argument("--out", required=True)
    publish = commands.add_parser("publish", help="replace this tool's own output with a checked staging folder")
    publish.add_argument("--staging", required=True)
    publish.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "stage":
            manifest = prepare.stage(args.staging)
            if not manifest["pdf_bytes_compared_with_golden"]:
                print("Limit: PDF bytes were not compared; this toolchain differs from the recorded one.")
            print("Fixture inventory passed; nothing has been published or submitted.")
        elif args.command == "check-output":
            prepare.check_output(args.out)
        else:
            changed = prepare.publish(args.staging, args.out)
            print(("Published" if changed else "Unchanged") + ": prepared inputs, not submitted.")
    except prepare.PrepareError as error:
        print(f"Refused: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
