"""Generate explicit synthetic walkthroughs; no evaluation labels or model calls."""

from pathlib import Path

from src.workflows.matching import MatchingRunner
from tests.extraction.helpers import HEADER, LINE
from tests.matching.helpers import PO, RECEIPT, make_request
from tests.matching.test_matching import confirmation


def main():
    directory = Path(__file__).resolve().parents[2] / "examples/matching"
    exact = make_request()
    ambiguous = make_request(
        invoice=[{**HEADER, **LINE, "po_line_number": ""}],
        pos=[PO, {**PO, "po_line_number": "2"}],
    )
    conflict = make_request(receipts=[RECEIPT, {**RECEIPT, "received_quantity": "20"}])
    reviewer = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])
    reviewer = reviewer.model_copy(update={"confirmations": (confirmation(reviewer),)})
    for name, req in [
        ("exact", exact),
        ("ambiguous", ambiguous),
        ("conflicting-receipts", conflict),
        ("reviewer", reviewer),
    ]:
        (directory / f"{name}-request.json").write_text(
            req.model_dump_json(indent=2) + "\n"
        )
        result = MatchingRunner()(req)
        print(
            name,
            "confirmed",
            sum(link.confirmed for link in result.links),
            "blockers",
            len(result.blockers),
            "attempts",
            len(result.attempts),
        )


if __name__ == "__main__":
    main()
