"""069 stage adapter for synthetic-API carousel presentation, not worker E2E."""

import os
import secrets
import subprocess
import tempfile

from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project


def run():
    with tempfile.TemporaryDirectory(prefix="xs069-progress-") as temp:
        project = Project("progress-presentation", secrets.token_hex(8), temp)
        try:
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            output = evidence_path(ROOT / "tasks/evidence/xSyncrAI-074")
            subprocess.run(
                ["node", "acceptance/progress-review.mjs"],
                cwd=ROOT / "frontend",
                env=dict(
                    os.environ,
                    XS_PROGRESS_ORIGIN=project.origin,
                    XS_PROGRESS_EVIDENCE=str(output),
                ),
                timeout=180,
                check=True,
            )
        finally:
            project.remove()


if __name__ == "__main__":
    run()
