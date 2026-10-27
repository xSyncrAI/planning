"""ASGI entry point: poetry run uvicorn application:application."""

from src.apis import create_app

application = create_app()
