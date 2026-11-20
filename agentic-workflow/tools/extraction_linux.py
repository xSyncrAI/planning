"""Run extraction in Linux; forward credentials by environment name only."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--budget-usd")
    parser.add_argument("--build", action="store_true")
    parser.add_argument(
        "--provider",
        choices=["normalized", "scripted", "openai", "anthropic"],
        default="scripted",
    )
    args = parser.parse_args()
    image = "xsyncrai-extraction-046:local"
    if args.build:
        subprocess.run(
            ["docker", "build", "-t", image, str(SERVICE)],
            check=True,
            stdout=sys.stderr,
        )
    env = dict(os.environ)
    command = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=16m",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
    ]
    for name in ("src", "examples"):
        command += [
            "--mount",
            f"type=bind,src={SERVICE / name},dst=/app/{name},readonly",
        ]
    real = "anthropic" if args.provider == "anthropic" else "openai"
    if args.live or args.provider in {"openai", "anthropic"}:
        from src.extraction_config import (
            AnthropicExtractionSettings,
            ExtractionSettings,
        )

        if args.model:
            env["SYNCRAI_EXTRACTION_MODEL"] = args.model
        # Settings reads process variables; temporary override does not write .env.
        if args.model:
            os.environ["SYNCRAI_EXTRACTION_MODEL"] = args.model
        if real == "anthropic":
            settings = AnthropicExtractionSettings.load()
            key_name = "ANTHROPIC_API_KEY"
        else:
            settings = ExtractionSettings.load()
            key_name = "OPENAI_API_KEY"
        # Forward only the selected provider's key, by name.
        for name, value in [
            (key_name, settings.api_key.get_secret_value()),
            ("SYNCRAI_EXTRACTION_MODEL", settings.model),
            ("SYNCRAI_EXTRACTION_INPUT_TOKENS", str(settings.input_tokens)),
            ("SYNCRAI_EXTRACTION_OUTPUT_TOKENS", str(settings.output_tokens)),
        ]:
            env[name] = value
            command += ["--env", name]
    if args.live:
        if not args.budget_usd:
            raise ValueError("budget_required")
        tail = [
            "python",
            "-m",
            "src.extraction_evaluate",
            "--live",
            "--budget-usd",
            args.budget_usd,
            "--provider",
            real,
        ]
    else:
        tail = ["python", "-m", "src.extraction_worker", "--provider", args.provider]
    return subprocess.run([*command, image, *tail], env=env).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print('{"error":"linux_extraction_configuration_failed"}', file=sys.stderr)
        raise SystemExit(2) from None
