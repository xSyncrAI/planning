"""Start the three local xSyncrAI services; Ctrl+C stops the process groups we own."""

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def command_output(command, cwd=None):
    try:
        return subprocess.check_output(
            command, cwd=cwd, text=True, stderr=subprocess.STDOUT
        ).strip()
    except subprocess.CalledProcessError as error:
        raise RuntimeError(error.output.strip()) from error


def prerequisites(ports):
    node = shutil.which("node")
    if not node:
        raise RuntimeError(
            "Node.js is missing. Install Node 24 (>=24.19.0 <25); see README prerequisites."
        )
    version = command_output([node, "--version"]).lstrip("v")
    numbers = tuple(int(part) for part in version.split(".")[:3])
    if not (24, 19, 0) <= numbers < (25, 0, 0):
        raise RuntimeError(
            f"Node {version} is selected; frontend requires >=24.19.0 <25. Run nvm use from frontend/ if you use nvm, then retry."
        )
    if not (ROOT / "frontend/node_modules/vite/bin/vite.js").is_file():
        raise RuntimeError(
            "Frontend dependencies missing. Run npm ci in frontend/ first."
        )
    interpreters = {}
    for folder, imports in [
        ("backend", "fastapi,uvicorn,httpx"),
        ("agentic-workflow", "fastapi,uvicorn,langgraph"),
    ]:
        python = ROOT / folder / ".venv/bin/python"
        if not python.is_file():
            raise RuntimeError(
                f"{folder}/.venv is missing. Follow {folder}/README.md to create its environment and run make install."
            )
        try:
            command_output(
                [
                    str(python),
                    "-c",
                    f'import sys; assert sys.version_info[:2] == (3,13), "Python 3.13 required"; import {imports}',
                ],
                cwd=ROOT / folder,
            )
        except RuntimeError as error:
            raise RuntimeError(
                f"{folder} environment is not ready: {error}. Follow {folder}/README.md and run make install."
            ) from error
        interpreters[folder] = python
    if len(set(ports)) != len(ports):
        raise RuntimeError("Choose three distinct ports.")
    for port in ports:
        if not 1 <= port <= 65535:
            raise RuntimeError(f"Invalid port: {port}")
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                raise RuntimeError(
                    f"Port {port} is unavailable. Stop its existing service or choose a different --*-port. No existing processes will be stopped."
                ) from error
    return node, interpreters


def stop_services(processes):
    # Kill only groups created by this invocation, including Uvicorn reload children.
    for process in processes:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 5
    for process in processes:
        try:
            process.wait(timeout=max(0.01, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            pass
    for process in processes:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend-port", type=int, default=5173)
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--workflow-port", type=int, default=8001)
    args = parser.parse_args()
    if os.name != "posix":
        parser.exit(
            1, "Use macOS/Linux or WSL; this launcher manages POSIX process groups.\n"
        )
    try:
        node, interpreters = prerequisites(
            [args.frontend_port, args.api_port, args.workflow_port]
        )
    except (RuntimeError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    logs = Path(tempfile.mkdtemp(prefix="xsyncrai-dev-"))
    processes, streams = [], []
    stopped = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda _signal, _frame: stopped.set())

    def start(name, command, cwd, overrides):
        env = os.environ.copy()
        env.update(overrides)
        env["PYTHONUNBUFFERED"] = "1"
        stream = (logs / f"{name}.log").open("w")
        streams.append(stream)
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        processes.append(process)
        return name, process

    api = f"http://127.0.0.1:{args.api_port}"
    workflow = f"http://127.0.0.1:{args.workflow_port}"
    frontend = f"http://127.0.0.1:{args.frontend_port}"
    try:
        services = []
        for folder, name, port, overrides in [
            ("agentic-workflow", "workflow", args.workflow_port, {}),
            ("backend", "api", args.api_port, {"SYNCRAI_WORKFLOW_BASE_URL": workflow}),
        ]:
            python = interpreters[folder]
            overrides["VIRTUAL_ENV"] = str(python.parent.parent)
            overrides["PATH"] = (
                str(python.parent) + os.pathsep + os.environ.get("PATH", "")
            )
            services.append(
                start(
                    name,
                    [
                        str(python),
                        "-m",
                        "uvicorn",
                        "application:application",
                        "--reload",
                        "--no-proxy-headers",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                    ],
                    ROOT / folder,
                    overrides,
                )
            )
        services.append(
            start(
                "frontend",
                [
                    node,
                    "node_modules/vite/bin/vite.js",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(args.frontend_port),
                    "--strictPort",
                ],
                ROOT / "frontend",
                {"SYNCRAI_DEV_API_TARGET": api},
            )
        )
        print(f"Starting xSyncrAI. Logs: {logs}", flush=True)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        pending = {workflow + "/health", api + "/health", frontend + "/diagnostics"}
        deadline = time.monotonic() + 30
        while pending and not stopped.is_set():
            for name, process in services:
                if process.poll() is not None:
                    raise RuntimeError(
                        f"{name} exited with code {process.returncode}; see {logs / (name + '.log')}"
                    )
            for url in list(pending):
                try:
                    with opener.open(url, timeout=0.5) as response:
                        if response.status == 200:
                            if url.endswith("/health") and json.load(response) != {
                                "status": "ok"
                            }:
                                continue
                            pending.remove(url)
                except (OSError, urllib.error.URLError, ValueError):
                    pass
            if pending and time.monotonic() >= deadline:
                raise RuntimeError(
                    f"Startup timed out waiting for {', '.join(sorted(pending))}. See {logs}"
                )
            if pending:
                stopped.wait(0.2)
        if not stopped.is_set():
            print(
                f"\nReady. Open {frontend}/diagnostics\nApplication API docs: {api}/docs\nWorkflow API docs: {workflow}/docs\n\nClick Run demo under Development connectivity.\nPress Ctrl+C here to stop all three services.\nLogs: {logs}",
                flush=True,
            )
        while not stopped.wait(0.5):
            for name, process in services:
                if process.poll() is not None:
                    raise RuntimeError(
                        f"{name} exited with code {process.returncode}; stopping the other services. See {logs / (name + '.log')}"
                    )
        return 0
    except (RuntimeError, OSError) as error:
        print(f"\n{error}", file=sys.stderr, flush=True)
        return 1
    finally:
        stop_services(processes)
        for stream in streams:
            stream.close()
        print(f"Services stopped. Logs retained at {logs}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
