"""069 connected real-service journey; reuses the complete review harness."""

from scripts.verify_decision_workspace import run

if __name__ == "__main__":
    run(
        complete_review=True,
        owner_journey=True,
        evidence_label="review-parity-077-owner069",
    )
