# Promotional Video
https://www.youtube.com/watch?v=D3lUpey-aes

# xSyncrAI

An AI-native business reconciliation, exception-management, and evidence-backed reporting platform. MVP 1 demonstrates the first procure-to-pay Business Pack using synthetic business data.

## Start here

New teammates only need these three documents to get oriented:

1. [Product overview and roadmap](docs/product/SyncrAI_Product_Context_and_Roadmap.md): the problem, users, product direction, and MVP boundaries. Begin with its **Start here** section.
2. [MVP 1 feature table](docs/product/SyncrAI-MVP1-Features.md): core, stretch, and later-release features at a glance.
3. [Architecture](docs/architecture/SyncrAI-MVP1-Architecture.md): service responsibilities, data ownership, processing, and implementation direction.

## Current implementation

The [application API](backend/README.md), [React/Material UI navigation shell](frontend/README.md), and [FastAPI/LangGraph demo service](agentic-workflow/README.md) are complete independent scaffolds. See the [task index](tasks/README.md) for verification evidence. A public development diagnostic at `/diagnostics` now connects React through the application API to the workflow demo; see [xSyncrAI-004](tasks/xSyncrAI-004.md) for verification and review status. [PostgreSQL migration and service-role tooling](database/README.md) now installs the reviewed schema through explicit commands and verifies it in disposable databases. Owner registration now persists pending accounts with pre-login CSRF protection; see [xSyncrAI-010](tasks/xSyncrAI-010.md). Owner verification API/email now uses real Mailpit links; see [xSyncrAI-011](tasks/xSyncrAI-011.md). Owner login/logout and revocable session APIs are implemented in [xSyncrAI-012](tasks/xSyncrAI-012.md). Password recovery API/email is implemented in [xSyncrAI-014](tasks/xSyncrAI-014.md). Owner batches and private whole-request file staging are implemented in [xSyncrAI-022](tasks/xSyncrAI-022.md); admitted files remain staged until the [automatic Linux/Compose validation gate](tasks/xSyncrAI-023.md) scans and validates their security profiles. Structured CSV/EML normalization now persists source records, exact values and citations through an automatic recoverable consumer; see [xSyncrAI-024](tasks/xSyncrAI-024.md). Authorized original evidence retrieval is implemented in [xSyncrAI-025](tasks/xSyncrAI-025.md), with security validation and tenant read authority required before returning bytes. Intake audit lineage and deterministic field provenance now have scoped inspection APIs; see [xSyncrAI-026](tasks/xSyncrAI-026.md). Owner intake finalization now freezes validated ready membership with explicit failed-file exclusion and retained history; see [xSyncrAI-027](tasks/xSyncrAI-027.md). The [Batches and Evidence library workspace](tasks/xSyncrAI-054.md) now connects persistent browsing, upload progress, security/normalization inspection, explicit intake finalization and safe original retrieval. The [Review queue and read-only case inspection](tasks/xSyncrAI-057.md) connect server search/filter/pagination with context-preserving navigation over the case APIs. Owner Start analysis now publishes initial cases and immutable pending requests from supported finalized owner evidence; see [038](tasks/xSyncrAI-038.md). [Application sync dispatch and guarded result storage](tasks/xSyncrAI-039.md) now provide immutable source hydration, retry/poll recovery and real owner execution feedback. The [integrated owner business pipeline](tasks/xSyncrAI-050.md) now runs 046–049 durably from frozen CSV/EML evidence and independently accepts current review/auto-clear outcomes with grounded case inspection. Client intake remains planned. The workflow demo is a credential-free synchronous graph and one-shot CLI, not a durable analysis worker. A [separate business graph skeleton](tasks/xSyncrAI-044.md) now validates synthetic CSV evidence, computes sample arithmetic, and demonstrates bounded credential-free adapters with explicit stubs; it does not implement production reconciliation or application result import.

[Source-aware extraction](tasks/xSyncrAI-046.md) now has a separate workflow command
for normalized CSV/EML and supported text-layer PDF invoices, with verified citations,
field blockers, supplied correction lineage and explicit OpenAI mode. See the
[workflow setup](agentic-workflow/README.md#source-aware-extraction-046). The intake
application now has an opt-in integrated PDF path with [072 integration and acceptance](tasks/xSyncrAI-072.md),
with guarded import, durable accounting and original-source inspection. Paid mode
remains disabled by default; see [setup](localdev/README.md#opt-in-pdf-extraction-072).

[Exact-first matching](tasks/xSyncrAI-047.md) now has a separate credential-free
command that verifies recorded extraction evidence, resolves supplier/PO/PO-line
links and receipt associations, and preserves conservative candidate sets and
reference conflicts. Optional suggestions are tested offline; reconciliation
rules, live matching AI and application import remain outside this slice.

[Durable batch progress](tasks/xSyncrAI-074.md) now connects real worker observations
to a five-stage processing carousel and reopenable workspace banner. Closing the
dialog or browsing leaves processing running; reload recovers active submissions.
Explicit `app_0030`/`wf_0008` deployment enables detailed telemetry; older jobs keep
honest execution totals with unavailable stage detail. See the
[progress contract and limits](backend/ANALYSIS.md#durable-stage-progress-074).

[Deterministic reconciliation](tasks/xSyncrAI-048.md) now has a separate
credential-free batch command over verified extraction and matching evidence.
It computes fixture-policy price/arithmetic checks, shared cumulative receipt/PO
quantity checks and duplicate candidates with explicit uncertainty and provenance.
Application import, production clearance and explanations remain outside this slice.

[Grounded explanations](tasks/xSyncrAI-049.md) now have a separate command over
replay-verified reconciliation results. It renders structured findings with exact
comparisons, uncertainty and source lineage, preserves shared finding identity,
and optionally uses OpenAI to select/order supported claims. Provider failure
retains a complete deterministic summary. See the
[walkthroughs](agentic-workflow/examples/explanation/README.md); application import,
browser delivery and production clearance remain outside this slice.

[Durable skeleton processing](tasks/xSyncrAI-045.md) now adds authenticated internal
submission/status APIs and a separate fenced PostgreSQL queue consumer around the
044 graph. Configured Compose starts the worker; results retain demonstration
limitations. Application dispatch/import and 046–049 orchestration remain separate.

[Owner correction APIs](tasks/xSyncrAI-037.md) now preserve immutable field/evidence-link history, enforce expected-version retries and mark batch analyses stale after material edits. [Owner Start analysis](backend/ANALYSIS.md) now supplies initial case creation and immutable submission; result dispatch/import remains separate. Owner-only [scoped decision APIs](tasks/xSyncrAI-040.md) now record resolve/reject/request-more commands with atomic receipts and history; owner decision controls, immutable receipt inspection and filtered Save & next are now connected under [058](tasks/xSyncrAI-058.md), whose full-story work remains ongoing. [Revision and run history APIs](tasks/xSyncrAI-041.md) now add discovery, pinned historical findings and recorded-versus-current decision applicability; browser revision/run viewers, wider field/link editing and foreground review recovery are implemented under [058](tasks/xSyncrAI-058.md), with [functional verification evidence](tasks/evidence/xSyncrAI-058/functional-completion-review.md) and separate [077 visual parity](tasks/xSyncrAI-077.md) tracking.

[Organization and batch summary APIs](tasks/xSyncrAI-042.md) now supply authoritative state counts, queue-compatible attention counts and exact review invoice amounts by currency. The [Evaluation workspace](tasks/xSyncrAI-059.md) now supports immutable aggregate publication and authorized report browsing; genuine held-out metrics remain unavailable until 064 publishes its measured run; [Operational Overview](tasks/xSyncrAI-053.md) connects these aggregates to exact values, coverage and matching queue filters.

The [HTML prototype](mocks/index.html) illustrates the intended experience; its uploads, codes, processing, and access controls are simulations. See [mock usage notes](mocks/README.md). Auto-clearance never authorizes payment.

## Run all three services for manual testing

After the [prerequisites](#install-the-prerequisites) and each service's one-time dependency setup are complete, run this from the repository root:

```bash
./scripts/dev.sh
```

Open **http://127.0.0.1:5173/diagnostics**, find **Development connectivity**, and click **Run demo**. Expect `Hello xSyncrAI`, a request UUID, `demo-v1`, and the executed steps. Try a different message and verify its whitespace is normalized. Empty/blank messages should show validation feedback. Overview, Batches, Evidence library and read-only case inspection now use real application APIs; Client requests remain planned. Evaluation browses published aggregates and honestly reports unmeasured quality until a genuine held-out report is available.

Keep the terminal open. **Ctrl+C stops all three services together**, including Python reload workers. Source edits reload automatically. The launcher prints API documentation links and a temporary directory containing separate frontend, API, and workflow logs. If a service exits, it stops the others. It does not install dependencies or stop existing processes; occupied ports produce an actionable error.

The shell script selects a supported Node 24 from PATH or Homebrew’s parallel installation (`/opt/homebrew/opt/node@24` or `/usr/local/opt/node@24`). It changes PATH only for the launched processes, not your shell profile. It requires the existing `backend/.venv`, `agentic-workflow/.venv`, and `frontend/node_modules`. You do not need to activate both Python environments: it selects each service's interpreter directly. If no supported Node is found, it prints an installation hint. You can also run `bash scripts/dev.sh`; additional arguments pass through to the Python launcher.

To avoid ports already in use:

```bash
./scripts/dev.sh --frontend-port 5174 --api-port 8081 --workflow-port 8002
```

The launcher wires the matching API/workflow targets automatically and prints the correct browser URL. Use macOS/Linux or WSL. It is a local diagnostic convenience, not the future Compose/database environment or story 060's automated acceptance suite. To intentionally stop just one dependency and inspect its error behavior, use the [separate-terminal instructions](frontend/README.md#three-service-connectivity-demo).

## Run with persistent local dependencies

Run `./scripts/compose.sh` to build, start, explicitly initialize, and check the whole local environment. Open the printed UI URL and click **Run demo**; use `./scripts/compose.sh down` to stop while retaining data.

The [Compose setup guide](localdev/README.md) runs built UI/API/workflow images alongside PostgreSQL, Mailpit, ClamAV, and private evidence volumes. It requires Docker/Compose rather than host Node/Python environments. Database initialization is explicit; ordinary startup never migrates. The current diagnostic remains synchronous; 039 supplies the application sync worker and explicitly reports unavailable business execution until 050; 045 now supplies a separate durable skeleton consumer. Use the host launcher above for source hot reload.

## Run automated connectivity acceptance

Run `./scripts/connectivity-smoke.sh` for real React → API → workflow browser acceptance, migration/database gates, dependency outages and isolated cleanup. See [prerequisites and scope](localdev/README.md#automated-connectivity-acceptance-060). It creates disposable resources and leaves existing developer/demo environments untouched.

## Run current owner-application acceptance

`./scripts/acceptance.sh` runs the consolidated [069 acceptance gate](localdev/owner_acceptance/README.md) on uniquely owned disposable services. Use `--list` to inspect coverage or `--stage A05` for an explicitly incomplete diagnostic run. It preserves the quick connectivity smoke command, uses offline synthetic providers by default, and does not depend on 064 held-out evaluation. Implementation progress and actual acceptance evidence are tracked in [069](tasks/xSyncrAI-069.md).

## Create local demo owners

Run `./scripts/demo.sh setup` for a separate demo environment with two verified synthetic owners and prepared input files. Files are prepared, not submitted, and no intake data is persisted; login is available through the session API; browser owner account pages, intake and read-only case browsing are implemented; ordinary case production and review actions remain planned. `./scripts/demo.sh reset --confirm xsyncrai_demo` replaces only that environment's database. See [Demo environment](localdev/README.md#demo-environment).

## Read next for your work

| Need | Reference |
| --- | --- |
| Pick a story or understand delivery milestones | [Delivery backlog, including Phase 1](docs/delivery/xSyncrAI-MVP1-Backlog.md) |
| Owner accounts, client links, expiring codes, local email, access controls | [Accounts and secure intake](docs/architecture/xSyncrAI-Accounts-and-Intake.md) |
| Synthetic examples, expected outcomes, proposed fixture policies | [Business scenarios](docs/product/xSyncrAI-MVP1-Business-Scenarios.md); fixture conventions still require confirmation |
| Run an application | [Backend](backend/README.md), [frontend](frontend/README.md), or [workflow service](agentic-workflow/README.md) setup |
| Review implemented behavior or a change's design | [Maintained OpenSpec specifications](openspec/specs/) and [archived changes](openspec/changes/archive/), linked from each task |
| Present the project | [Overview PowerPoint](presentations/SyncrAI-MVP1-POC.pptx), [Keynote](presentations/SyncrAI-MVP1-POC.key), [speaking script](presentations/SyncrAI-Presentation-Script.txt) |
| Understand earlier planning changes | [Historical alignment record](docs/history/SyncrAI-Roadmap-Alignment.md); optional background, not onboarding reading |

## HTTP contracts

Inspect delivered endpoints in each API’s `/docs`. The [HTTP contract guide](docs/architecture/xSyncrAI-HTTP-Contracts.md) distinguishes live OpenAPI snapshots from planned business components and documents the aggregate check: `backend/.venv/bin/python scripts/contracts.py check`.

## Maintaining documentation

Product direction lives in the product overview; release classification lives in the feature table. Architecture owns technical boundaries; accounts/intake owns detailed access controls and numeric defaults. Link to these sources instead of copying their requirements into milestone plans or task notes.

Edit story fields, acceptance criteria, dependencies, and status in [backlog JSON](docs/delivery/xSyncrAI-MVP1-Backlog.json), then run:

```bash
python3 scripts/render_backlog.py
python3 scripts/render_backlog.py --check
```

The generated Markdown preserves manually authored milestone guidance. Task files hold concise completion evidence and OpenSpec links. The [task-tracking PowerPoint](presentations/xSyncrAI-MVP1-Task-Tracker.pptx) is an earlier snapshot and is regenerated separately.

## Team onboarding skill

The [project-context skill](skills/xsyncrai-project-context/SKILL.md) directs assistants to current sources. Ask: “Read `skills/xsyncrai-project-context/SKILL.md` and onboard me to xSyncrAI for my role.” It is a repository resource, not installed in teammates' personal skill directories.

## Project-specific OpenSpec skills

The shared wrappers in `skills/` combine the installed OpenSpec workflows with this project's documentation, `tasks/` records, and JSON backlog conventions. They reuse one [project workflow reference](skills/xsyncrai-project-context/references/spec-driven-development.md), rather than copying the project specification.

| Skill | Use it to |
| --- | --- |
| [xsyncrai-explore](skills/xsyncrai-explore/SKILL.md) | Investigate a story; capture task notes when requested |
| [xsyncrai-propose](skills/xsyncrai-propose/SKILL.md) | Create OpenSpec planning artifacts and a linked task record |
| [xsyncrai-update](skills/xsyncrai-update/SKILL.md) | Revise an existing plan and reconcile task notes |
| [xsyncrai-apply](skills/xsyncrai-apply/SKILL.md) | Implement the change and record verification/progress |
| [xsyncrai-sync](skills/xsyncrai-sync/SKILL.md) | Merge delta specs into maintained specs without archiving |
| [xsyncrai-archive](skills/xsyncrai-archive/SKILL.md) | Archive reviewed work and refresh task/documentation links |

### What spec-driven development means here

Agree on the expected behavior before implementing it. A **specification** describes what should happen, including failure cases; a **design** explains how we will build it; an **implementation checklist** breaks the work into verifiable steps. OpenSpec organizes these files into a **change**, which is a named piece of proposed work.

For example, xSyncrAI-004 is the backlog story about connecting the three applications. Its OpenSpec change might have a descriptive name such as `connect-three-applications`. The story ID and change name are different identifiers, linked in the task record. That name is illustrative: the assistant should check existing changes before creating one.

The xSyncrAI skills are instructions for your coding assistant. They read and follow the underlying OpenSpec skills, add our project context, and maintain task records. They are not terminal commands or background services.

### Install the prerequisites

Install the following before starting development. Commands in this section run in your **terminal**; skill prompts run in your **coding assistant chat**. The setup commands below use macOS/Linux shell syntax; Windows teammates can use WSL for the same commands.

| Tool | Project requirement | Why it is needed |
| --- | --- | --- |
| Git | Available on your PATH | Clone the repository and review changes |
| Node.js | **24.19.0 or newer within Node 24** (`>=24.19.0 <25`) | Run the frontend and install the npm-based OpenSpec CLI; see `frontend/package.json` |
| npm | Installed with Node.js; verify with `npm --version` | Install frontend dependencies and OpenSpec |
| Python | **3.13.x** (`>=3.13,<3.14`) | Run both FastAPI services and their checks |
| Poetry | **2.x**, installed inside each Python service's activated virtual environment | Install locked Python dependencies and run service commands |
| OpenSpec CLI | Install with the command below | Manage specification-driven changes |
| Coding assistant | One able to read repository files and use the existing OpenSpec skills | Run the project-aware skill workflows |

**1. Install Node.js and npm.** Follow the [official npm installation guide](https://docs.npmjs.com/downloading-and-installing-node-js-and-npm/) and choose the project's Node 24 version rather than an arbitrary latest major. npm is included with the standard Node.js installation. If you already use nvm, the repository's `frontend/.nvmrc` selects Node 24:

```bash
cd frontend
nvm install
nvm use
node --version
npm --version
cd ..
```

The `nvm` commands require nvm to be installed first; otherwise use the installer/version-manager instructions linked above. Check that the installed Node 24 patch satisfies `frontend/package.json`.

**2. Install Python 3.13.** Use the [official Python downloads](https://www.python.org/downloads/) and choose a 3.13.x release for your platform. On macOS, if you already use Homebrew, an alternative is:

```bash
brew install python@3.13
```

Verify the specific interpreter, since your machine's default `python3` may point to another version:

```bash
python3.13 --version
```

**3. Install OpenSpec after Node/npm.** Run the requested npm installation, documented in the [OpenSpec installation guide](https://github.com/Fission-AI/OpenSpec/blob/main/docs/installation.md):

```bash
npm install -g @fission-ai/openspec@latest
openspec --version
```

OpenSpec's own Node minimum can be lower than this frontend's requirement; use the project's Node 24 requirement for both. With a Node version manager, install OpenSpec while the project Node version is active. If a command is not found, reopen the terminal and check the selected runtime and PATH.

**4. Open the project and verify OpenSpec.** Clone the repository if needed, then work from its root:

```bash
git clone https://github.com/xSyncrAI/planning.git
cd planning
openspec list --json
openspec list --specs
```

If you already have a checkout (possibly named `SyncrAI`), open that directory instead of cloning again. This repository already has an OpenSpec project: do not run `openspec init` as a routine onboarding step. Installing the CLI does not register project-specific wrappers; this checkout supplies their registration links under `.agents/skills/`. Use the explicit file-reading prompts below if skill discovery has not refreshed.

**5. Install application dependencies only for the services you need.** Follow the maintained [frontend](frontend/README.md), [backend](backend/README.md), and [workflow service](agentic-workflow/README.md) READMEs. The frontend uses `npm ci`. Each Python service gets its own Python 3.13 `.venv`; after activating that environment, install Poetry with:

```bash
python -m pip install "poetry>=2,<3"
```

Then follow that service's `make install`, verification, and startup instructions. These are independent scaffolds today, so there is no single command that starts an integrated application. PostgreSQL, Mailpit, and durable workers belong to later integration work and are not required to run the current standalone scaffolds or start planning a story.

### Before your first task

Open this repository in your coding assistant and follow the three **Start here** links above. You can also ask:

> Read `skills/xsyncrai-project-context/SKILL.md` and onboard me to xSyncrAI as a backend developer. Explain what is implemented and what remains planned.

The project-aware wrappers are maintained under `skills/` and registered for project discovery through relative symlinks in `.agents/skills/`. Open this checkout in Codex and type `$xsyncrai-` to find them. If they do not appear, start a new session or restart the app so skill discovery can refresh. The “Read … and use it …” prompts below are a fallback. Use shorthand such as `$xsyncrai-propose xSyncrAI-004` in assistant chat, not your terminal. Teammates need the registration links as well as the source folders when pulling these changes.

The existing OpenSpec skills and CLI are dependencies. Ask the assistant to check availability before starting; it should report a missing dependency rather than silently installing tools or initializing another project. From the repository root, `openspec list --json` lists active changes and `openspec list --specs` lists maintained specifications. No active changes can be a normal result.

### Walk through your first story

Use xSyncrAI-004 below as an example; replace it with your assigned story. Review its acceptance criteria and dependencies in the [backlog](docs/delivery/xSyncrAI-MVP1-Backlog.md), and check the [task index](tasks/README.md) for work already started. You do not need to run every skill for every task.

1. **Explore when the approach is unclear.** Ask:

   > Read `skills/xsyncrai-explore/SKILL.md` and help me explore xSyncrAI-004. Inspect the existing services and explain the smallest approach that meets the backlog acceptance criteria.

   Expect findings, options, and questions. This does not implement anything or automatically write notes. When you want a record, say:

   > Record our confirmed decisions and open questions in `tasks/xSyncrAI-004.md` and update the task index. Do not implement yet.

2. **Create a reviewable plan.** Ask:

   > Read `skills/xsyncrai-propose/SKILL.md` and use it to plan xSyncrAI-004 using the backlog, architecture, and our confirmed decisions.

   Expect a linked task record and an OpenSpec proposal, behavior specifications, design, and implementation checklist. Review scope, inputs/outputs, failure behavior, dependencies, and verification steps. A complete plan does not mean the feature is built.

3. **Revise the plan if needed.** Ask:

   > Read `skills/xsyncrai-update/SKILL.md` and revise the linked xSyncrAI-004 change to account for this feedback: [describe the change].

   The assistant follows the underlying update workflow, explains affected artifacts, and requests confirmation where that workflow requires it. This step changes planning, not application code.

4. **Implement the agreed change.** Ask:

   > I approve the plan. Read `skills/xsyncrai-apply/SKILL.md` and implement the OpenSpec change linked from xSyncrAI-004. Run the relevant checks and record results in the task file.

   Expect implementation, verified checklist progress, concise evidence, and synchronized story/task status. If a design issue emerges, resolve it before accepting a different behavior. Apply does not automatically commit, push, or archive.

5. **Review the result yourself.** Read the changes and recorded checks, run the relevant services using their READMEs, and compare observed behavior with acceptance criteria. A placeholder screen or passing health endpoint is not evidence that the complete business flow works. Request corrections when needed; report failures rather than marking work complete.

6. **Archive reviewed work.** Ask:

   > I reviewed xSyncrAI-004 and it meets the agreed acceptance criteria. Read `skills/xsyncrai-archive/SKILL.md` and archive its linked OpenSpec change, syncing its specifications and updating task links.

   Expect completion checks, specification synchronization and validation, preserved change history, and refreshed links. Archiving does not delete the implementation or create a Git commit. Request committing/pushing separately according to the team's review process.

**Optional sync:** If you need maintained specifications updated while keeping the change active, ask the assistant to read `skills/xsyncrai-sync/SKILL.md` and sync the linked change. Most teammates can let the archive workflow handle this at the end. Syncing specs does not prove implementation is complete.

### Where to find things afterward

| Location | What it answers |
| --- | --- |
| Backlog JSON and generated Markdown | What is the story, its acceptance, dependencies, and current status? |
| `tasks/xSyncrAI-###.md` | Which change belongs to this story, what was decided/delivered, and how was it verified? |
| `openspec/changes/<change-name>/` | What is the active proposal, specification delta, design, and implementation checklist? |
| `openspec/specs/` | What behavior contracts have been incorporated into the maintained specification set? Check task evidence before assuming implementation. |
| `openspec/changes/archive/` | What was proposed and delivered in a completed change? |
| Each service's README | How do I install, run, and check that application? |

The assistant edits story data in JSON, runs `scripts/render_backlog.py`, and keeps task/index status aligned. Do not manually edit generated backlog story sections or duplicate OpenSpec checklists in task notes. When resuming in a new chat, provide the story ID and ask the assistant to read its task file and linked change before proceeding. If a skill shorthand is unavailable, use the explicit file-reading prompt above.

Maintained presentation files live in `presentations/`. Temporary builds in `.presentation-build/` and generated copies in `output/` are excluded from version control. The product name is **xSyncrAI**; existing filenames and planned repository slugs remain unchanged.

