"""Worker container capability probe, distinct from process liveness."""

from src.config import Settings
from src.durable_config import database_file
from src.durable_store import DurableStore


def main():
    store = None
    try:
        settings = Settings()
        if not settings.durable_enabled:
            return 1
        store = DurableStore(database_file(settings.database_file))
        return 0 if store.ready() else 1
    except Exception:
        return 1
    finally:
        if store:
            store.close()


if __name__ == "__main__":
    raise SystemExit(main())
