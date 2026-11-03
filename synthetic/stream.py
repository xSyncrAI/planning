"""Hash-derived, order-independent value stream (design D3).

Every value is SHA-256 over: seed bytes, NUL, UTF-8 path, NUL, decimal counter.
No library pseudo-random algorithm is used, so output is stable across Python
versions and independent of generation order.
"""

import hashlib

BASE32 = "abcdefghijklmnopqrstuvwxyz234567"


class Stream:
    def __init__(self, seed: bytes):
        if len(seed) != 32:
            raise ValueError("Seed must be 32 bytes")
        self._seed = seed

    def block(self, path: str, counter: int = 0) -> bytes:
        return hashlib.sha256(self._seed + b"\0" + path.encode("utf-8") + b"\0" + str(counter).encode()).digest()

    def integer(self, path: str, upper: int) -> int:
        """Uniform integer in [0, upper) by rejection sampling."""
        if upper <= 0:
            raise ValueError("upper must be positive")
        span = 1 << 64
        limit = span - (span % upper)
        counter = 0
        while True:
            value = int.from_bytes(self.block(path, counter)[:8], "big")
            if value < limit:
                return value % upper
            counter += 1

    def digits(self, path: str, count: int) -> str:
        return "".join(str(self.integer(f"{path}#{i}", 10)) for i in range(count))

    def key(self, path: str, length: int = 26) -> str:
        """Opaque lowercase base32 key; encodes nothing about its path."""
        return "".join(BASE32[self.integer(f"{path}#{i}", 32)] for i in range(length))

    def choice(self, path: str, items):
        return items[self.integer(path, len(items))]

    def permutation(self, path: str, items):
        """Seeded Fisher-Yates permutation; depends on the seed and list only."""
        result = list(items)
        for i in range(len(result) - 1, 0, -1):
            j = self.integer(f"{path}#{i}", i + 1)
            result[i], result[j] = result[j], result[i]
        return result
