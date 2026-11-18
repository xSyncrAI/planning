"""Explicit credential-free adapter for the PDF walkthrough, never a real model."""

from src.contracts.extraction import Proposal, ProposalField
from src.workflows.extraction import pdf_citation


class ScriptedExtractor:
    method = "scripted"

    async def extract(self, doc, parsed, timeout):
        fields = []
        for path in parsed["field_paths"]:
            refs = tuple(
                pdf_citation(doc, r, 0, len(r["text"]))
                for r in parsed["regions"]
                if r["field_path"] == path
            )
            fields.append(
                ProposalField(
                    field_path=path,
                    raw=" ".join(r.text_raw for r in refs) if refs else None,
                    uncertain=False,
                    references=refs,
                )
            )
        return Proposal(fields=tuple(fields))
