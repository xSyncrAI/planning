# xSyncrAI backend

FastAPI scaffold for xSyncrAI-001, following the previous `assistant_service`
application entry point, application factory, and `src/apis` organization.
Requires Python 3.13 and Poetry 2.x.

## Setup

From the repository root, create and activate the backend virtual environment,
then install Poetry inside it:

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install "poetry>=2,<3"
poetry --version
make install
cp .env.example .env
make start
```

If `backend/.venv` already exists with Python 3.13, skip the environment-creation
command and activate it. Poetry uses the active virtual environment and installs
project dependencies from `poetry.lock`. Poetry itself is installed in that same
environment by the pip command above.

In each new terminal, run `cd backend` from the repository root and
`source .venv/bin/activate` before using the Make targets. These activation
commands apply to macOS/Linux shells.

Configuration has working local defaults; copying `.env.example` is optional.
Invalid configuration stops application creation before the server starts.

| Setting | Default | Purpose |
| --- | --- | --- |
| `SYNCRAI_APP_NAME` | `xSyncrAI API` | Nonempty application title shown in OpenAPI/docs |
| `SYNCRAI_ENVIRONMENT` | `local` | One of `local`, `test`, `development`, `staging`, `production` |
| `SYNCRAI_DEBUG` | `false` | Boolean debug setting; keep disabled outside local development |

Process environment variables override `.env` values, which override defaults.
The optional `.env` file is read from the current working directory, so run Make
commands from `backend`. No database, workflow service, mail service, or model
provider is needed for this scaffold.

Keep `poetry.lock` with the project for repeatable dependency installs. Poetry is
installed as a developer tool inside the activated environment, rather than as an
application dependency; use `make install` without a destructive environment sync.

- API docs: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json
- Health: http://127.0.0.1:8000/health
- Liveness: http://127.0.0.1:8000/health/live

Health checks indicate that the API process is running. Database and other
external dependency readiness checks will be added when those services exist.

```bash
make check
make start PORT=8081
```

Use Ctrl+C to stop the server. Run commands from `backend` so `.env` is loaded
from that directory. `make build` is an alias for installing dependencies.

With the server running, verify the local HTTP endpoints in another terminal:

```bash
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:8000/health/live
curl --fail http://127.0.0.1:8000/openapi.json
```

Both health responses are `{"status":"ok"}`. Open `/docs` in a browser for the
interactive API documentation. For `make start PORT=8081`, use port 8081 in these
URLs instead. The development server binds to loopback by default.
