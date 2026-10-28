# workflow-service-runtime Specification

## Purpose

Provide an independently runnable local workflow service with isolated configuration, process health, and discoverable contracts before durable business analysis is introduced.

## Requirements

### Requirement: Independent workflow startup
The workflow service SHALL start on `127.0.0.1:8001` by default through its documented local command, allow a documented port override, and operate without the application API, frontend, database, model credentials, or external services.

#### Scenario: Default startup
- **WHEN** a developer follows setup and starts the workflow service without an optional environment file or external services
- **THEN** the API accepts requests on loopback port 8001 independently of the other applications

#### Scenario: Alternate local port
- **WHEN** the developer starts the service with its documented port override set to 8002
- **THEN** it serves requests on loopback port 8002

### Requirement: Isolated validated configuration
The service SHALL accept `SYNCRAI_WORKFLOW_APP_NAME`, `SYNCRAI_WORKFLOW_ENVIRONMENT`, and `SYNCRAI_WORKFLOW_DEBUG` through process variables or an optional `.env` in its documented working directory. Process variables SHALL override file values. Invalid known settings SHALL prevent startup.

#### Scenario: Defaults
- **WHEN** no workflow configuration overrides are present
- **THEN** the API title is `xSyncrAI Workflow API`, the environment is `local`, and debug is false

#### Scenario: File and process configuration
- **WHEN** a valid local file configures the service and a process variable overrides its application name
- **THEN** the process name wins while other configured values remain effective

#### Scenario: Invalid known configuration
- **WHEN** startup uses an empty name, unsupported environment, or invalid boolean debug value
- **THEN** validation fails before requests can be served

#### Scenario: Application-service configuration remains separate
- **WHEN** only `SYNCRAI_APP_NAME` is set and there is no workflow name override
- **THEN** the workflow API retains its own default title

### Requirement: Liveness and API discovery
GET `/health` and `/health/live` SHALL return HTTP 200 with `{"status":"ok"}` for a serving process, without claiming dependency readiness. `/docs` and `/openapi.json` SHALL expose the configured title, health routes, and versioned demo request/result contracts.

#### Scenario: Inspect a standalone service
- **WHEN** a developer requests health and discovery endpoints with no database or model configured
- **THEN** both health routes return their defined body and the documentation/schema expose the demo endpoint and its contracts

### Requirement: Reproducible service setup
The service SHALL provide its own dependency manifest, lockfile, credential-free environment example, and documented environment/install/start/worker/check commands compatible with Python 3.13 and Poetry 2.x. Setup SHALL NOT require modifying another application's environment.

#### Scenario: Fresh teammate environment
- **WHEN** a teammate follows the service README in a new Python 3.13 environment
- **THEN** locked dependencies install and documented checks run successfully without backend imports, copied credentials, or another application's virtual environment
