"""One-shot JSON worker entry point; no queue or running API required."""

import sys

from pydantic import ValidationError

from src.contracts.demo import DemoRequest
from src.workflows.demo import DemoRunner, Runner, execute_demo


def main(runner: Runner | None = None) -> int:
    try:
        request = DemoRequest.model_validate_json(sys.stdin.read())
    except (ValidationError, UnicodeError):
        print("invalid_demo_request", file=sys.stderr)
        return 2

    try:
        result = execute_demo(request, runner if runner is not None else DemoRunner())
    except Exception:
        print("demo_execution_failed", file=sys.stderr)
        return 1
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
