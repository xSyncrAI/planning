"""063 private process barriers, mounted only by the disposable acceptance runner."""

import asyncio
import sys
from pathlib import Path


async def gate(name, identity=None):
    path = Path("/faults") / name
    marker = name + ("." + str(identity) if identity is not None else "") + ".observed"
    async with asyncio.timeout(90):
        while path.exists():
            (Path("/faults") / marker).touch()
            await asyncio.sleep(0.05)


def main():
    sys.path.insert(0, "/app")
    if sys.argv[1] == "workflow":
        import src.durable_worker as module

        original = module.Worker.execute

        async def execute(self, job):
            await gate("execute", job["request_id"])
            await original(self, job)

        module.Worker.execute = execute
        raise SystemExit(module.main())
    else:
        import src.sync_worker as module

        original = module.SyncWorker.promote

        async def promote(self, job):
            await gate("promote", job["request_id"])
            await original(self, job)

        module.SyncWorker.promote = promote
        raise SystemExit(module.main())


if __name__ == "__main__":
    main()
