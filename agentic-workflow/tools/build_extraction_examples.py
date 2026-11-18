"""Development-only synthetic example writer; never imported by extraction."""

import json
import sys
from pathlib import Path

SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE.parent))
sys.path.insert(0, str(SERVICE))
from synthetic.render.documents import pdf_bytes  # noqa: E402
from synthetic.render.layout import invoice_placements  # noqa: E402

from tests.extraction.helpers import HEADER, LINE, request  # noqa: E402


def main():
    out = SERVICE / "examples/extraction"
    out.mkdir(exist_ok=True)
    cases = []
    for name, layout, count, missing in [
        ("classic", "P1", 1, False),
        ("variant", "P2", 1, False),
        ("five-missing-tax", "P2", 5, True),
    ]:
        header = {k: v for k, v in HEADER.items() if k != "source_invoice_record_id"}
        header["invoice_total"] = str(20 * count) + ".00"
        if missing:
            header.pop("tax")
        lines = [
            {
                **LINE,
                "line_number": str(n),
                "po_line_number": str(n),
                "item_code": f"IT{n}",
            }
            for n in range(1, count + 1)
        ]
        source = dict(layout=layout, header=header, lines=lines)
        placements = invoice_placements(
            source, {f"IT{n}": "Synthetic item" for n in range(1, count + 1)}
        )
        data = pdf_bytes(placements, "Synthetic invoice")
        (out / (name + ".pdf")).write_bytes(data)
        req = request(data, "pdf")
        (out / (name + "-request.json")).write_text(
            req.model_dump_json(indent=2) + "\n"
        )
        expected = {f"header.{k}": v for k, v in header.items()}
        if missing:
            expected["header.tax"] = None
        for n, line in enumerate(lines, 1):
            expected.update({f"lines.{n}.{k}": v for k, v in line.items()})
        cases.append(
            dict(
                name=name,
                request_file=name + "-request.json",
                expected=expected,
                required_blocker="header.tax" if missing else None,
            )
        )
    (out / "evaluation-labels.json").write_text(
        json.dumps(dict(cases=cases), indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
