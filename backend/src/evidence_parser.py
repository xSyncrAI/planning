"""Launch and reap a bounded, credential-free structural parser."""

import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

CHILD = Path(__file__).with_name("evidence_child.py").resolve()


def command(profile):
    args = [sys.executable, "-I", str(CHILD), profile]
    env = {"LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if sys.platform != "linux":
        raise ValueError("Evidence validation requires Linux/Compose")
    return args, env


def parse(stream, profile, timeout=30):
    args, env = command(profile)
    if timeout <= 0:
        return "validation_resource_limit"
    stream.seek(0)
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            args,
            stdin=stream,
            stdout=output,
            stderr=subprocess.DEVNULL,
            env=env,
            cwd="/",
            start_new_session=True,
            close_fds=True,
        )
        try:
            process.wait(timeout=min(30, timeout))
            output.seek(0)
            data = output.read(4097)
            if process.returncode or len(data) > 4096:
                return "validation_resource_limit"
            result = json.loads(data)
            reason = result["reason"]
            if reason not in (
                None,
                "empty_file",
                "type_mismatch",
                "malformed_content",
                "unsupported_content",
                "unsafe_content",
                "validation_resource_limit",
            ):
                return "malformed_content"
            return reason
        except subprocess.TimeoutExpired:
            return "validation_resource_limit"
        except (ValueError, KeyError, TypeError):
            return "malformed_content"
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
