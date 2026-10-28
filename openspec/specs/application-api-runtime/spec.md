# application-api-runtime Specification

## Purpose

Provide an independently runnable application API with predictable local configuration, process-liveness responses, and discoverable API documentation for xSyncrAI development.

## Requirements

### Requirement: Independent local startup
The application API SHALL start through the documented local development command on loopback port 8000 by default, without requiring a database, workflow service, mail service, or model provider.

#### Scenario: Start with valid local defaults
- **WHEN** a developer follows the documented setup and starts the service with no optional environment file or external services running
- **THEN** the API accepts HTTP requests on `127.0.0.1:8000`

#### Scenario: Select an alternate development port
- **WHEN** the developer starts the service with the documented port override set to 8081
- **THEN** the API accepts HTTP requests on loopback port 8081

### Requirement: Validated configuration
The application SHALL support `SYNCRAI_APP_NAME`, `SYNCRAI_ENVIRONMENT`, and `SYNCRAI_DEBUG` through environment variables and an optional `.env` file in the documented working directory. Environment variables SHALL take precedence over file values. Invalid known settings SHALL prevent startup.

#### Scenario: Default configuration
- **WHEN** no supported setting overrides or `.env` file are present
- **THEN** the application title is `xSyncrAI API`, the environment is `local`, and debug is disabled

#### Scenario: Environment overrides a file
- **WHEN** `.env` defines an application name and the process environment defines a different `SYNCRAI_APP_NAME`
- **THEN** the process environment's name is used as the API title

#### Scenario: Optional file supplies settings
- **WHEN** the documented working directory contains a valid `.env` file and no conflicting process override
- **THEN** the configured name, environment, and debug values are used

#### Scenario: Reject invalid known settings
- **WHEN** startup is attempted with an unsupported environment, an empty application name, or an invalid boolean debug value
- **THEN** configuration validation fails before the application accepts requests

### Requirement: Process liveness
The API SHALL expose GET `/health` and GET `/health/live`, each returning HTTP 200 and the JSON body `{"status":"ok"}` when the process is serving requests. These responses SHALL indicate process liveness only and SHALL NOT claim external dependency readiness.

#### Scenario: Both health routes respond
- **WHEN** a client requests either health route on the running API
- **THEN** it receives HTTP 200 with `{"status":"ok"}` without an external dependency check

### Requirement: API discovery
The application SHALL expose interactive API documentation at `/docs` and its OpenAPI document at `/openapi.json`. The schema SHALL identify the configured application title and describe both health routes.

#### Scenario: Discover available endpoints
- **WHEN** a developer requests `/docs` and `/openapi.json` locally
- **THEN** the documentation page is available and the JSON schema contains the configured title and both health paths

### Requirement: Reproducible developer setup
The project SHALL document its supported runtime and environment activation, provide a dependency lockfile and a credential-free example environment file, and provide documented commands to install dependencies and run formatting, lint, and tests.

#### Scenario: New teammate setup
- **WHEN** a teammate uses Python 3.13 and Poetry 2.x to follow the backend setup instructions in a new virtual environment
- **THEN** dependencies install from the project lockfile and the documented checks can be run successfully

#### Scenario: Example settings are safe to share
- **WHEN** a teammate inspects the example environment file
- **THEN** it lists supported local settings with no real credentials and agrees with the documented defaults
