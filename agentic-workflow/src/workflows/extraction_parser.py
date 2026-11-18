"""Cancellable subprocess with finite input/output, scrubbed env and guaranteed reap."""

import asyncio
import json
import os
import signal
import sys
import tempfile
from pathlib import Path

CHILD = Path(__file__).resolve().parents[1] / "extraction_child.py"
LIMIT = 256 * 1024


async def parse(data, timeout):
    if sys.platform != "linux":
        raise ValueError("parser_platform_unsupported")
    with tempfile.TemporaryFile() as output:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            str(CHILD),
            stdin=asyncio.subprocess.PIPE,
            stdout=output,
            stderr=asyncio.subprocess.DEVNULL,
            env={"LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"},
            cwd="/",
            start_new_session=True,
            close_fds=True,
        )
        try:
            async with asyncio.timeout(min(15, timeout)):
                await process.communicate(data)
            output.seek(0)
            raw = output.read(LIMIT + 1)
            if process.returncode or len(raw) > LIMIT:
                raise ValueError("parser_resource_limit")
            result = json.loads(raw)
            if "error" in result:
                raise ValueError(result["error"])
            if set(result) != {
                "parser_version",
                "layout",
                "regions",
                "field_paths",
                "line_count",
            }:
                raise ValueError("parser_failed")
            return result
        except TimeoutError as e:
            raise ValueError("parser_resource_limit") from e
        finally:
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            await process.wait()
