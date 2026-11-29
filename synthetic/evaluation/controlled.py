"""Operational value-only injection for the explicit offline recovery deployment."""

import json
import subprocess
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.private import canonical


def profiles(cohort, entries):
    result = []
    for entry in entries:
        if entry["representation"] != "pdf_controlled":
            continue
        root = Path(cohort) / "evaluator/rendered"
        matches = list((root / "controlled").glob("*/" + entry["location"]["document_key"] + ".json"))
        if len(matches) != 1:
            raise EvaluationError("controlled_observation_missing")
        supplied = json.loads(matches[0].read_bytes())
        replacements = {"header." + k: v["value"] for k, v in supplied["fields"].items()}
        for index, line in enumerate(supplied["lines"], 1):
            replacements.update({f"lines.{index}." + k: v["value"] for k, v in line.items()})
        result.append(dict(selector=supplied["fields"]["invoice_number"]["value"], replacements=replacements))
    return result


def configure(environment, values):
    if not environment.store.read("environment.json").get("offline_pdf"):
        if values:
            raise EvaluationError("controlled_requires_offline_deployment")
        return
    from synthetic.evaluation.probes import workers

    command = (
        "import sys,json;from pathlib import Path;p=Path('/tmp/evaluation-controlled.json');"
        "v=json.load(sys.stdin);p.write_text(json.dumps(v)) if v else p.unlink(missing_ok=True)"
    )
    for container in workers(environment):
        subprocess.run(
            ["docker", "exec", "-i", container, "python", "-c", command],
            input=canonical(values),
            check=True,
            capture_output=True,
            timeout=30,
        )
