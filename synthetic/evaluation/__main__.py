"""Evaluator-only CLI. Explicit roots/settings, redacted status, no implicit live calls."""

import argparse
import json
import sys
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.config import Configuration
from synthetic.evaluation.private import PrivateStore, compose_boundaries, guard_root


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    development = commands.add_parser("build-development", help="build public development inputs privately")
    development.add_argument("--cohort-root", required=True)
    development.add_argument("--dataset", choices=("v0.1", "v0.2"), default="v0.1")
    for name in (
        "check-config",
        "prepare",
        "resume",
        "execute-initial",
        "execute-replays",
        "execute-probes",
        "score",
        "export",
    ):
        command = commands.add_parser(name)
        command.add_argument("--config", required=True)
        command.add_argument("--run-root", required=True)
        command.add_argument("--cohort-root", required=True)
        if name != "check-config":
            command.add_argument("--commitment", required=True)
    for name in ("environment-start", "environment-stop", "mark-compromised"):
        command = commands.add_parser(name)
        command.add_argument("--run-root", required=True)
        command.add_argument("--cohort-root", required=True)
        if name == "environment-start":
            command.add_argument("--runtime-root", required=True)
            command.add_argument("--offline-pdf", action="store_true")
            command.add_argument("--extraction-config")
            command.add_argument("--key-file")
    args = parser.parse_args(argv)
    try:
        if args.command == "build-development":
            from synthetic.evaluation.development import build

            build(args.cohort_root, args.dataset)
            print("development_cohort_built")
            return 0
        if args.command in {"environment-start", "environment-stop", "mark-compromised"}:
            store = PrivateStore(
                args.run_root,
                forbidden=(args.cohort_root, *compose_boundaries()),
                create=args.command == "environment-start",
            )
            if args.command == "mark-compromised":
                if not (store.root / "compromised.json").exists():
                    store.write("compromised.json", dict(compromised=True))
                print("cohort_marked_compromised")
                return 0
            from synthetic.evaluation.environment import Environment, attach

            if args.command == "environment-stop":
                attach(store, args.cohort_root).cleanup()
                print("environment_stopped")
            else:
                environment = Environment(store, args.runtime_root, args.cohort_root)
                try:
                    manifest = environment.provision(
                        offline_pdf=args.offline_pdf, extraction_config=args.extraction_config, key_file=args.key_file
                    )
                except BaseException:
                    environment.cleanup()
                    raise
                print("environment_ready organization_id=" + manifest["organization_id"])
            return 0
        raw = Path(args.config).read_bytes()
        if len(raw) > 1024 * 1024:
            raise EvaluationError("config_too_large")
        config = json.loads(raw)
        Configuration.parse(config)
        if args.command == "check-config":
            guard_root(args.run_root, forbidden=(args.cohort_root, *compose_boundaries()))
            print("configuration_valid")
            return 0
        from synthetic.evaluation import preparation

        record = json.loads(Path(args.commitment).read_bytes())
        operation = preparation.prepare if args.command == "prepare" else preparation.resume
        frozen = operation(args.run_root, args.cohort_root, config, record)
        if args.command in {"prepare", "resume"}:
            print("run_prepared" if args.command == "prepare" else "run_verified")
            return 0
        store = PrivateStore(args.run_root, forbidden=(args.cohort_root, *compose_boundaries()))
        if args.command in {"execute-initial", "execute-replays", "execute-probes"}:
            if config["cohort"] == "independent_heldout" and (store.root / "compromised.json").exists():
                raise EvaluationError("cohort_compromised")
            from synthetic.evaluation.environment import attach
            from synthetic.evaluation.execution import execute_initial, execute_replays
            from synthetic.evaluation.probes import execute_probes

            execute = {
                "execute-initial": execute_initial,
                "execute-replays": execute_replays,
                "execute-probes": execute_probes,
            }[args.command]
            execute(attach(store, args.cohort_root), args.cohort_root, frozen)
            print("execution_observations_recorded")
        elif args.command == "score":
            from synthetic.evaluation.assessment import score_run

            value = score_run(store, args.cohort_root, frozen)
            store.put("scores.json", value)
            print("scores_recorded")
        elif args.command == "export":
            from synthetic.evaluation.assessment import score_run
            from synthetic.evaluation.publication import export_report

            scored = score_run(store, args.cohort_root, frozen)
            if scored != store.read("scores.json"):
                raise EvaluationError("score_observations_changed")
            value = export_report(frozen, scored, compromised=(store.root / "compromised.json").exists())
            store.put("aggregate.json", value)
            print("aggregate_exported")
        return 0
    except EvaluationError as exc:
        print(f"refused: {exc}", file=sys.stderr)
    except Exception:
        print("refused: evaluator_operation_failed", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
