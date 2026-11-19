"""Rebuild credential-free standalone walkthroughs from explicit synthetic evidence."""

from pathlib import Path

from tests.matching.helpers import PO, RECEIPT
from tests.reconciliation.helpers import batch, invoice


def main():
    root = Path(__file__).resolve().parents[2] / "examples/reconciliation"
    root.mkdir(exist_ok=True)
    examples = {
        "clean": batch(),
        "cumulative": batch(
            [
                invoice(quantity="40", line_amount="400", invoice_total="400"),
                invoice(
                    quantity="40",
                    line_amount="400",
                    invoice_total="400",
                    invoice_number="INV-2",
                ),
            ],
            pos=[{**PO, "ordered_quantity": "100"}],
            receipts=[{**RECEIPT, "received_quantity": "50"}],
        ),
        "uncertain": batch([invoice(quantity="")]),
        "duplicate": batch([invoice(), invoice(invoice_total="21", line_amount="21")]),
    }
    for name, req in examples.items():
        (root / (name + "-request.json")).write_text(
            req.model_dump_json(indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
