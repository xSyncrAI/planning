"""Explicit executable adapters. Historical live runs are references only."""

from localdev.owner_acceptance.manifest import ROOT

BACKEND = str(ROOT / "backend/.venv/bin/python")
WORKFLOW = str(ROOT / "agentic-workflow/.venv/bin/python")
SYNTHETIC = str(ROOT / "synthetic/.venv/bin/python")


def module(name, *args, python=BACKEND):
    return [python, "-m", "localdev.owner_acceptance.probe", "module", name, *args]


COMMANDS = {
    "A01": [
        module("localdev.connectivity_smoke"),
        [
            BACKEND,
            "-m",
            "localdev.owner_acceptance.probe",
            "file",
            "scripts/contracts.py",
            "check",
        ],
    ],
    "A02": [module("localdev.acceptance.run")],
    "A03": [
        module(
            "pytest",
            "synthetic/tests",
            "synthetic/heldout/tests",
            "synthetic/adversarial/tests",
            "synthetic/demo/tests",
            "-q",
            python=SYNTHETIC,
        ),
        module(
            "pytest",
            "synthetic/heldout/tests/test_containers.py",
            "-m",
            "containers",
            "-q",
            python=SYNTHETIC,
        ),
        module("scripts.verify_demo", "--only", "setup", "reset"),
    ],
    "A04": [
        *[
            module("database.verify_" + name)
            for name in (
                "intake",
                "validation",
                "normalization",
                "content",
                "provenance",
                "finalization",
                "upload_requests",
                "corrections",
                "link_discovery",
            )
        ],
        module("scripts.verify_intake_workspace"),
    ],
    "A05": [module("scripts.verify_owner_journey")],
    "A06": [
        module("scripts.verify_matching_workspace"),
        module("scripts.verify_extraction_workspace"),
        module("scripts.verify_owner_linux"),
        module(
            "pytest",
            "agentic-workflow/tests/extraction",
            "agentic-workflow/tests/matching",
            "agentic-workflow/tests/reconciliation",
            "agentic-workflow/tests/explanation",
            "agentic-workflow/tests/integration",
            "agentic-workflow/tests/test_business.py",
            "agentic-workflow/tests/test_business_transport.py",
            "agentic-workflow/tests/test_worker.py",
            "agentic-workflow/tests/test_durable.py",
            "agentic-workflow/tests/test_matching_contracts.py",
            "agentic-workflow/tests/test_pdf_contracts.py",
            "agentic-workflow/tests/test_contract_release.py",
            "-q",
            python=WORKFLOW,
        ),
    ],
    "A07": [
        module("scripts.verify_review_parity_baseline", "--delivery"),
        module("scripts.verify_check_cards"),
        module("scripts.verify_progress_workspace"),
    ],
    "A08": [
        [
            "node",
            "frontend/node_modules/vitest/vitest.mjs",
            "run",
            "--root",
            "frontend",
            "src/evaluation",
        ],
        module("database.verify_evaluation_publication"),
        module("scripts.verify_evaluation_workspace"),
    ],
    "A09": [module("scripts.verify_workflow_recovery")],
}
# A10 is supervisor closure, not an assertion subprocess.
TIMEOUTS = {key: 7200 for key in COMMANDS}
TIMEOUTS.update(A01=2400, A02=1800, A05=3600, A07=3600, A08=1800)
