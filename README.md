# xSyncrAI

An AI-native business reconciliation, exception-management, and evidence-backed reporting platform. MVP 1 demonstrates the first procure-to-pay Business Pack using synthetic business data.

## Project folders

| Folder | Contents |
| --- | --- |
| [`docs/product/`](docs/product/) | Canonical product context and roadmap, project concept, and MVP feature list |
| [`docs/architecture/`](docs/architecture/) | Architecture, owner accounts, and secure client-intake design |
| [`docs/delivery/`](docs/delivery/) | Phase 1 plan, task backlog, and structured backlog data |
| [`tasks/`](tasks/) | Working task files and an index of status, owners, and related OpenSpec changes |
| [`docs/history/`](docs/history/) | Roadmap alignment and planning decision history |
| [`presentations/`](presentations/) | Project overview in PowerPoint/Keynote, speaking script, and task-tracking PowerPoint |
| [`mocks/`](mocks/) | Interactive HTML prototype and usage notes |
| [`skills/`](skills/) | Shareable project-context skill for teammate onboarding |

## Start here

1. [Product Context and Roadmap](docs/product/SyncrAI_Product_Context_and_Roadmap.md) is the canonical product direction and release boundary.
2. [MVP 1 features](docs/product/SyncrAI-MVP1-Features.md) separates core requirements from stretch and later releases.
3. [Architecture and implementation plan](docs/architecture/SyncrAI-MVP1-Architecture.md) describes React/Material UI, FastAPI, LangGraph, and PostgreSQL.
4. [Phase 1 plan](docs/delivery/SyncrAI-MVP1-Phase1.md) defines the foundation and secure-intake delivery gate.
5. [Delivery backlog](docs/delivery/xSyncrAI-MVP1-Backlog.md) tracks 65 core and 3 stretch items. [JSON source](docs/delivery/xSyncrAI-MVP1-Backlog.json) supports the [task-tracking PowerPoint](presentations/xSyncrAI-MVP1-Task-Tracker.pptx).
6. Open [the HTML prototype](mocks/index.html) to explore the proposed user experience; see its [usage notes](mocks/README.md).

For access design, see [owner account creation](docs/architecture/xSyncrAI-Account-Access.md) and [secure client uploads](docs/architecture/SyncrAI-Client-Intake.md). For presenting the project, use the [overview PowerPoint](presentations/SyncrAI-MVP1-POC.pptx), [Keynote copy](presentations/SyncrAI-MVP1-POC.key), and [speaking script](presentations/SyncrAI-Presentation-Script.txt).

For synthetic examples and proposed acceptance criteria, read [MVP 1 business scenarios and expected results](docs/product/xSyncrAI-MVP1-Business-Scenarios.md). This draft complements the approved scope; its fixture policies still require team confirmation.

## Team onboarding skill

The shareable [xSyncrAI project-context skill](skills/xsyncrai-project-context/SKILL.md) guides a teammate or AI assistant through the documentation, MVP boundaries, architecture, client uploads, and delivery backlog. It reads the maintained project documents rather than replacing them.

To use it from this checkout, ask your assistant: “Read `skills/xsyncrai-project-context/SKILL.md` and use it to onboard me to xSyncrAI. Explain how MVP 1 works and which documents and stories matter for my role.” Teammates can also read the file directly. This repository copy has not been installed into anyone's personal skill directory; its UI metadata is included for use when installed.

## Scope and status

These resources describe planned capabilities, not a completed application. The HTML prototype simulates processing and access controls. Local implementation will use Mailpit to capture real server-generated verification codes. Auto-clearance records a reconciliation outcome and does not authorize payment.

The product name is **xSyncrAI**. Existing resource filenames and proposed repository slugs remain unchanged. Relative links reflect the folder structure above.

Temporary presentation builds in `.presentation-build/`, generated copies in `output/`, environment files, and macOS metadata remain excluded from version control. The maintained presentation files live in `presentations/`.
