"""xSyncrAI-070 wrapper -> container credential-boundary check (evidence tooling).

Runs the unmodified `tools/extraction_linux.py` main() and observes the argv and
environment it hands to `subprocess.run`. The real Docker CLI and daemon then run
that argv with exactly two documented changes: `--network none` is inserted after
`docker run` (so no container can reach any provider), and with `--dump` the image
command is replaced by a dump of the container's environment variable names and a
canary scan. This is not a Docker mock: every container really starts.

Usage: wrapper_boundary.py [--dump] -- <wrapper arguments>
Prints one JSON line. Run it under `env -i` with canary keys only.
"""

import importlib.util
import json
import os
import subprocess
import sys

SERVICE = os.path.join(os.path.dirname(__file__), "../../../../agentic-workflow")
SERVICE = os.path.abspath(SERVICE)
WRAPPER = os.path.join(SERVICE, "tools", "extraction_linux.py")
IMAGE = "xsyncrai-extraction-046:local"
CANARIES = [v for k, v in os.environ.items() if k.endswith("_API_KEY")]
assert CANARIES and all(v.startswith("canary-") for v in CANARIES)
DUMP = (
    "import os,json;"
    "print(json.dumps(dict(names=sorted(os.environ),"
    "anthropic=os.environ.get('ANTHROPIC_API_KEY'),"
    "openai=os.environ.get('OPENAI_API_KEY'))))"
)


def main():
    dump = sys.argv[1] == "--dump"
    args = sys.argv[sys.argv.index("--") + 1 :]
    observed = []
    original = subprocess.run

    def observe(argv, **kwargs):
        argv = list(argv)
        env = kwargs.get("env")
        entry = dict(
            argv=argv,
            forwarded=[argv[i + 1] for i, a in enumerate(argv) if a == "--env"],
            canary_in_argv=any(c in a for c in CANARIES for a in argv),
        )
        if env is not None:
            entry["docker_cli_env_names"] = sorted(env)
        observed.append(entry)
        if argv[:2] == ["docker", "run"]:
            argv = ["docker", "run", "--network", "none", *argv[2:]]
            if dump:
                argv = [*argv[: argv.index(IMAGE) + 1], "python", "-c", DUMP]
            kwargs.setdefault("capture_output", True)
            kwargs.setdefault("text", True)
            result = original(argv, **kwargs)
            entry["container_exit"] = result.returncode
            entry["container_stdout"] = result.stdout
            entry["container_stderr_tail"] = result.stderr[-300:]
            entry["canary_in_container_output"] = any(
                c in result.stdout or c in result.stderr for c in CANARIES
            )
            return result
        return original(argv, **kwargs)

    subprocess.run = observe
    spec = importlib.util.spec_from_file_location("extraction_linux", WRAPPER)
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    sys.argv = [WRAPPER, *args]
    try:
        code = wrapper.main()
    except SystemExit as e:
        code = e.code
    except Exception as e:
        # Mirror the wrapper's own __main__ handling: sanitized exit 2.
        code = 2
        observed.append(dict(wrapper_exception=type(e).__name__))
    report = dict(wrapper_args=args, dump=dump, wrapper_exit=code, calls=observed)
    text = json.dumps(report)
    if not dump:
        assert not any(c in text for c in CANARIES), "canary reached the report"
    # Only the --dump variant prints forwarded values; name them, never echo them.
    for name, value in os.environ.items():
        if name.endswith("_API_KEY"):
            text = text.replace(value, f"<canary:{name}>")
    print(text)


if __name__ == "__main__":
    main()
