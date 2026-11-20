"""Process/schema readiness; business executor availability is reported separately."""

from src.config import Settings
from src.sync_store import SyncStore


def main():
    store = None
    try:
        settings = Settings()
        if not settings.sync_enabled:
            return 1
        store = SyncStore(settings.sync_database_file)
        return 0 if store.call("sync_ready") else 1
    except Exception:
        return 1
    finally:
        if store:
            store.close()


if __name__ == "__main__":
    raise SystemExit(main())
