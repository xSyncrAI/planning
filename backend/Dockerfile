FROM python:3.13-slim-bookworm@sha256:281d39ff02e3b389401586134ff9e6572954687822a58055ec07a60ded4e0b7f AS dependencies
ENV POETRY_VIRTUALENVS_CREATE=false PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir poetry==2.2.1
RUN apt-get update && apt-get install -y --no-install-recommends libseccomp2 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/pyproject.toml backend/poetry.lock backend/README.md ./
RUN poetry install --only main --no-root --no-interaction
# A narrow common build input, not a copy of the workflow service or provider
# adapters. Both services execute exactly these 046 parser sources.
COPY agentic-workflow/src/extraction_child.py /opt/syncrai-pdf/src/extraction_child.py
COPY agentic-workflow/src/workflows/extraction_pdf.py agentic-workflow/src/workflows/extraction_values.py /opt/syncrai-pdf/src/workflows/

FROM dependencies AS runtime
RUN useradd --uid 10001 --create-home app && mkdir -p /data/quarantine /data/evidence && chown -R app:app /data
COPY backend/application.py ./
COPY backend/src ./src
USER app
CMD ["uvicorn", "application:application", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]

FROM dependencies AS admin
WORKDIR /workspace
COPY backend/alembic.ini ./backend/
COPY backend/migrations ./backend/migrations
COPY agentic-workflow/alembic.ini ./agentic-workflow/
COPY agentic-workflow/migrations ./agentic-workflow/migrations
COPY database/__init__.py database/manage.py database/settings.py database/provision.py database/provenance_backfill.py ./database/
COPY database/evaluation ./database/evaluation
COPY localdev ./localdev
ENTRYPOINT ["python", "-m", "localdev.manage"]
CMD ["--help"]

FROM dependencies AS validation-test
RUN poetry install --with dev --no-root --no-interaction
COPY backend/src ./src
COPY backend/tests ./tests
CMD ["python", "-m", "pytest", "tests/test_evidence_validation.py", "-q"]

FROM validation-test AS validation-check
RUN useradd --uid 10001 --create-home app
USER app
RUN python -m pytest tests/test_evidence_validation.py tests/test_structured_evidence.py tests/test_normalization_parser.py tests/test_evidence_normalization.py tests/test_evidence_content.py tests/test_intake_provenance.py -q -p no:cacheprovider

# Harness-only contract peer; never referenced by the product Compose file.
FROM runtime AS sync-peer
COPY localdev/sync_peer.py /app/sync_peer.py
CMD ["uvicorn", "sync_peer:app", "--host", "0.0.0.0", "--port", "8002", "--no-access-log"]
