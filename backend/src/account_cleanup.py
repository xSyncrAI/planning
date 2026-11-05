"""Explicit bounded cleanup, using the auth-only capability file."""

import argparse

from src.accounts import AccountStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    store = None
    try:
        store = AccountStore(args.config)
        print(
            f"Removed {store.cleanup()} expired pre-login contexts (batch limit 1000)"
        )
        print(
            f"Removed {store.cleanup_verification()} old verification records "
            "(up to 1000 per table)"
        )
        print(f"Removed {store.cleanup_login()} old login attempts (batch limit 1000)")
        print(
            f"Removed {store.cleanup_recovery()} old recovery records "
            "(up to 1000 per table)"
        )
    except Exception:
        raise SystemExit(
            "Account cleanup failed; verify capability and database"
        ) from None
    finally:
        if store:
            store.close()


if __name__ == "__main__":
    main()
