"""Restricted stage operations. No network, tool registry or SDK retries.

046/049 can replace these adapters without broadening stage inputs. Scripted
adapters are constructor-only test/demo dependencies, never runtime labels.
"""

from src.contracts.business import (
    ExplainInput,
    Explanation,
    ExtractedField,
    Extraction,
    MatchInput,
    Source,
    Suggestion,
)


class StubProvider:
    async def extract(self, sources: tuple[Source, ...], timeout: float):
        return Extraction(
            fields=tuple(
                ExtractedField(
                    name=s.location.column, raw=s.text_raw, reference_id=s.reference_id
                )
                for s in sources
            )
        )

    async def suggest(self, data: MatchInput, timeout: float):
        return Suggestion(supplier_id=data.supplier_id, po_line_id=data.po_line_id)

    async def explain(self, data: ExplainInput, timeout: float):
        return Explanation(claims=data.claims, method="stub")


class ScriptedProvider(StubProvider):
    """Each script item is a stage response, exception or async callable."""

    def __init__(self, *, extract=(), match=(), explain=()):
        self.scripts = {
            "extract": list(extract),
            "match": list(match),
            "explain": list(explain),
        }

    async def dispatch(self, stage, data, timeout, default):
        if not self.scripts[stage]:
            return await default(data, timeout)
        item = self.scripts[stage].pop(0)
        if isinstance(item, Exception):
            raise item
        return await item(data, timeout) if callable(item) else item

    async def extract(self, sources, timeout):
        return await self.dispatch("extract", sources, timeout, super().extract)

    async def suggest(self, data, timeout):
        return await self.dispatch("match", data, timeout, super().suggest)

    async def explain(self, data, timeout):
        return await self.dispatch("explain", data, timeout, super().explain)
