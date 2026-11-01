"""Deterministic service-local export, without a server or dependency connection."""

import json

from src.apis import create_app
from src.config import Settings


def export():
    settings = Settings(
        _env_file=None,
        app_name="xSyncrAI API",
        environment="test",
        debug=False,
        workflow_base_url="http://127.0.0.1:8001",
        workflow_timeout_seconds=5,
    )
    return create_app(settings).openapi()


if __name__ == "__main__":
    print(json.dumps(export(), sort_keys=True, indent=2))
