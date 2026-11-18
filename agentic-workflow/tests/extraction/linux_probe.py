"""Run with the workflow image; no pytest, credentials or network needed."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from src.contracts.extraction import ExtractionRequest, Proposal, ProposalField
from src.workflows import extraction_parser
from src.workflows.extraction import ExtractionRunner, pdf_citation


class Scripted:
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


async def main():
    examples = Path("/app/examples/extraction")
    for name in ("classic", "variant", "five-missing-tax"):
        data = (examples / f"{name}.pdf").read_bytes()
        parsed = await extraction_parser.parse(data, 15)
        assert parsed["line_count"] == (5 if name == "five-missing-tax" else 1)
        req = ExtractionRequest.model_validate_json(
            (examples / f"{name}-request.json").read_bytes()
        )
        result = await ExtractionRunner(Scripted()).run(req)
        assert bool(result.blockers) == (name == "five-missing-tax")
    real_create = asyncio.create_subprocess_exec
    children = []

    async def track(*args, **kwargs):
        assert set(kwargs["env"]) == {"LANG", "PYTHONDONTWRITEBYTECODE"}
        process = await real_create(*args, **kwargs)
        children.append(process)
        return process

    extraction_parser.asyncio.create_subprocess_exec = track
    with tempfile.TemporaryDirectory() as directory:
        child = Path(directory) / "hang.py"
        child.write_text("import time\ntime.sleep(60)\n")
        original = extraction_parser.CHILD
        extraction_parser.CHILD = child
        try:
            try:
                await extraction_parser.parse(b"", 0.05)
            except ValueError as e:
                assert str(e) == "parser_resource_limit"
            else:
                raise AssertionError("timeout did not fire")
            assert children[-1].returncode is not None
            task = asyncio.create_task(extraction_parser.parse(b"", 15))
            await asyncio.sleep(0.05)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert children[-1].returncode is not None
            child.write_text('import sys\nsys.stdout.write("x"*300000)\n')
            try:
                await extraction_parser.parse(b"", 2)
            except ValueError:
                pass
            else:
                raise AssertionError("output cap did not fire")
        finally:
            extraction_parser.CHILD = original
    # Isolate in a separate child so the probe itself can finish normally.
    code = """import sys,os,resource,socket,json
sys.path.insert(0,"/app")
from src.extraction_child import isolate
isolate()
assert resource.getrlimit(resource.RLIMIT_AS)[0] == 512*1024*1024
assert resource.getrlimit(resource.RLIMIT_FSIZE)[0] == 256*1024
for operation in (lambda:open("/etc/passwd"),lambda:socket.socket(),lambda:os.fork()):
 try:operation()
 except OSError:pass
 else:raise AssertionError("capability allowed")
try:bytearray(600*1024*1024)
except MemoryError:pass
else:raise AssertionError("memory cap not enforced")
print("isolated")
"""
    p = await real_create(
        sys.executable,
        "-c",
        code,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={"LANG": "C.UTF-8"},
    )
    out, err = await p.communicate()
    assert p.returncode == 0, (out, err)
    print(
        json.dumps(
            dict(
                platform=sys.platform,
                pdfs=3,
                timeout_reaped=True,
                cancellation_reaped=True,
                output_cap=True,
                memory_cap=True,
                filesystem_denied=True,
                network_denied=True,
                fork_denied=True,
                environment_scrubbed=True,
            )
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
