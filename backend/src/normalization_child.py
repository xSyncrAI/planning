"""Credential-free Linux adapter entry point; all code loads before isolation."""

import codecs
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_child import isolate
from src.evidence_profile import InvalidContent
from src.structured_evidence import AdapterFailure, records

LIMIT = 128 * 1024 * 1024
LINE_LIMIT = 16 * 1024 * 1024


def main():
    try:
        for name in ("utf-8", "utf-8-sig", "ascii"):
            codecs.lookup(name)
        # Preload lazy stdlib email parsing code without interpreting input.
        list(
            records(b"From: demo@example.test\nContent-Type: text/plain\n\nDemo", "eml")
        )
        isolate(LIMIT)
        data = sys.stdin.buffer.read(10_000_001)
        if len(data) > 10_000_000:
            raise AdapterFailure("normalization_resource_limit")
        total, count = 0, 0
        for item in records(data, sys.argv[1]):
            line = json.dumps(item, ensure_ascii=True).encode() + b"\n"
            total += len(line)
            count += 1
            if len(line) > LINE_LIMIT or total > LIMIT - 1024 or count > 200001:
                raise AdapterFailure("normalization_resource_limit")
            sys.stdout.buffer.write(line)
        print(json.dumps(dict(type="complete", items=count)))
    except AdapterFailure as exc:
        print(json.dumps(dict(type="error", reason=exc.reason)))
    except (MemoryError, RecursionError):
        print(json.dumps(dict(type="error", reason="normalization_resource_limit")))
    except (InvalidContent, ValueError, UnicodeError):
        print(json.dumps(dict(type="error", reason="invalid_mapping")))


if __name__ == "__main__":
    main()
