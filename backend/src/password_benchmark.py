"""Credential-free local hash measurement; prints only aggregate timings."""

import json
import platform
import resource
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from src.passwords import PasswordService


def run():
    service = PasswordService()

    def measure(_):
        start = time.perf_counter()
        service.hash("synthetic benchmark glacier 81")
        return (time.perf_counter() - start) * 1000

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(measure, range(20)))
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "machine": platform.machine(),
                "samples": len(values),
                "concurrency": 2,
                "median_ms": round(statistics.median(values), 2),
                "p95_ms": round(sorted(values)[18], 2),
                "process_peak_rss_platform_units": resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss,
                "argon2": {"memory_kib": 65536, "iterations": 3, "parallelism": 4},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
