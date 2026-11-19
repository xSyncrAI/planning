"""Install/select the supported immutable analysis policy in an explicit target."""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from src.analysis_policy import main as provision

    try:
        provision()
    except Exception:
        raise SystemExit(
            "Analysis configuration installation failed; check the explicit target, "
            "migration and immutable policy version"
        ) from None


if __name__ == "__main__":
    main()
