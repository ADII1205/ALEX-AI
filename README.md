# ALEX — Adaptive Logic and Execution System

**One assistant. Connected intelligence.**

[Explore ALEX website](https://alex-ai-showcase.vercel.app) · [Interactive landing page source](site/index.html) · [Website setup](site/README.md) · [Contact project owner](https://alex-ai-showcase.vercel.app/#contact)

An extensible, local-first AI automation framework built with n8n, Python, SQLite and Ollama. ALEX is designed around bounded tool orchestration: natural language requests are routed to a native n8n AI Agent, while deterministic Python commands manage tasks and saved notes. Public research, private workspace metadata and MCP extensions use separate authenticated entry points.

> **v0.3.0 — developer preview.** Source code and inactive workflow templates are provided. The offline suite covers command handling, mock integrations and graph structure; live n8n import, real model tool calls and third-party credentials still need local verification. This is a single-user development project, not an unrestricted autonomous assistant or a production service.

### Read a public page with Obscura

Use `/browse https://example.com/` through the authenticated core gateway or ask the research specialist to summarize a single approved HTTPS link. [Enable and test the optional browser](docs/OBSCURA.md). It is off in the base Compose configuration. The direct command works without Ollama.

## Workflow previews

ALEX's tool ecosystem is split into independent, authenticated workflows to keep public research and private workspace data separate. These n8n-style vector diagrams are generated from the committed JSON graphs, using service-identifying icons and readable tool names; the app integrations are Python-backed HTTP tools, not native app nodes. These are documentation diagrams, not live n8n screenshots or evidence of successful execution. Credentials and live integration testing are still required.

### Telegram text and voice gateway

[![Telegram Trigger, voice transcription and ALEX agent routes](assets/alex-telegram-workflow.svg)](assets/alex-telegram-workflow.svg)

[Import Telegram gateway](workflows/alex-telegram.json) · [Setup and privacy guide](docs/TELEGRAM.md)

A Telegram Trigger receives private text or optional voice messages. The owner allowlist is deny-by-default; voice transcription is disabled until explicitly enabled. Requests use an explicit public, workspace or personal route, keeping the agents separate. The bot returns text. This new template has graph and JavaScript checks, but live Telegram, voice and n8n execution remain unverified.

### ALEX tool ecosystem

[![All configured ALEX tools, grouped by independent agent](assets/alex-tool-ecosystem.svg)](assets/alex-tool-ecosystem.svg)

*Click the image to inspect every tool at full size. The workflows are independently invoked; a central dispatcher is not implemented yet.*

### Private workspace — Gmail, Calendar, Drive, GitHub, Slack and Todoist

![Workspace agent and named service tools](assets/alex-workspace-workflow.svg)

[Import workspace workflow](workflows/alex-workspace.json) · Read-only metadata and task listing; no email sending or event creation.

### Other reusable workflow templates

| Agent | Preview | Import JSON |
|---|---|---|
| Public research & utilities | [View workflow image](assets/alex-agent-workflow.svg) | [Import template](workflows/alex-agent.json) |
| Personal memory & tasks | [View workflow image](assets/alex-personal-workflow.svg) | [Import template](workflows/alex-personal.json) |
| MCP extension | [View workflow image](assets/alex-mcp-workflow.svg) | [Import template](workflows/alex-mcp.json) |
| Research specialist | [View workflow image](assets/alex-research-workflow.svg) | [Import template](workflows/alex-research.json) |
| Developer specialist | [View workflow image](assets/alex-developer-workflow.svg) | [Import template](workflows/alex-developer.json) |
| Daily briefing specialist | [View workflow image](assets/alex-daily-workflow.svg) | [Import template](workflows/alex-daily.json) |
| Explicit command gateway | Local task and note commands | [Import template](workflows/alex-core.json) |
| Telegram gateway | [View workflow image](assets/alex-telegram-workflow.svg) | [Import template](workflows/alex-telegram.json) |

## Features and intended uses

| Template | Tools / responsibilities | Example request |
|---|---|---|
| `alex-agent.json` | 11 public research and utility tools | Find papers on drug delivery and calculate a percentage |
| `alex-personal.json` | 6 local task, note and utility tools | List my open tasks and recall my saved project note |
| `alex-workspace.json` | 6 optional workspace connectors plus calculator and clock | List my upcoming events and recent Drive files |
| `alex-research.json` | 4 search tools + optional Obscura reader | Summarize https://example.com/ |
| `alex-developer.json` | 4 developer tools | Find open-source libraries for API testing |
| `alex-daily.json` | 4 briefing tools | Show weather for a public city and holidays for a country |
| `alex-mcp.json` | Calculator + configurable native MCP Client Tool | Explore an operator-approved read-only MCP server |
| `alex-core.json` | Explicit task, note, optional browsing and text-generation commands | `/task add Finish lab report` |
| `alex-telegram.json` | Owner-restricted Telegram text and opt-in voice gateway | `/workspace list upcoming events` |

There are 22 distinct Python-backed read-only tools across the seven agent templates (some are shared), plus an optional MCP connector. The six specialized agent templates run independently; the public agent does not delegate to them automatically. An optional Telegram text/voice gateway is now provided as an unverified developer-preview template. Voice output, full email reading/sending, automatic multi-agent delegation and a web dashboard remain roadmap features.

## Architecture

```mermaid
flowchart TD
    U[Authenticated local API client] --> G[Explicit command gateway]
    U --> A[Public agent]
    U --> P[Personal agent]
    U --> W[Workspace agent]
    U --> S[Specialist or MCP agent]
    G --> C[Python command router]
    P --> T[Bounded Python tools]
    W --> T
    A --> T
    S --> T
    A -. model .-> O[Ollama]
    P -. model .-> O
    W -. model .-> O
    S -. model .-> O
    C --> D[(SQLite tasks and notes)]
    T --> D
    T --> PUB[Opt-in public APIs]
    T --> B[Optional Obscura page reader]
    C --> B
    T --> PRIV[Opt-in private metadata APIs]
    S -. configured MCP template only .-> M[Approved MCP server]
```

A webhook authenticates the request with a header credential. A JavaScript validation node checks the input; the n8n AI Agent uses an Ollama model to select a connected HTTP tool. Each Python endpoint validates arguments and returns bounded JSON. The core command gateway bypasses model tool selection and supports intentional local writes. All agent tools are read-only except whatever an operator explicitly exposes through the optional MCP server; only allow read-only tools there. The workflow graph is the tool boundary, not the prompt alone. Do not combine private and public tools without a separate data-loss-prevention design. Chat turns are independent; SQLite persists explicitly saved notes and tasks, not automatic conversation history.

### Technology decisions

- **n8n:** importable orchestration graphs with model/tool connections.
- **Python standard library:** small auditable API, input validation, bounded HTTP calls, arithmetic without eval, SQLite queries using bound parameters.
- **SQLite:** durable personal tasks and key/value notes without a separate database.
- **Ollama:** local model inference; choose a tool-capable model suitable for your hardware.
- **Docker Compose:** repeatable local services with persistent volumes; only n8n is published on localhost.
- **MCP:** optional extension for explicitly trusted tool servers, isolated from private workspace data.
- **GitHub Actions:** reproducible Python tests.

## Quick start

1. Install Docker with Compose v2. Download or clone this project and open its directory.
2. Copy `.env.example` to `.env` (`cp .env.example .env` or PowerShell `Copy-Item .env.example .env`). Generate a random n8n encryption key with `python -c "import secrets; print(secrets.token_hex(32))"` and save it as `N8N_ENCRYPTION_KEY`. Generate a different random secret for webhook authentication. Never commit either value.
3. Start n8n, Python core and Ollama:

   ```sh
   docker compose --profile ai up -d --build
   docker compose exec ollama ollama pull qwen2.5:3b
   ```

   The explicit command gateway works without Ollama; omit `--profile ai` for core-only use. Set `AI_ENABLED=true` if you also want `/ask` and `/draft` on that gateway. Local AI may be slow or unreliable with smaller models. The provided default image tags are not pinned to tested versions; pin them after verifying on your machine.
4. Visit `http://localhost:5678`, create the n8n owner account, and import `workflows/alex-core.json` and your preferred agent template. All templates are inactive on export.
5. In each imported webhook node, create/select a Header Auth credential with name `X-ALEX-Key` and your independently generated secret. In each Ollama model node, configure the Ollama credential with base URL `http://ollama:11434`, select your downloaded model, and confirm it supports tools. The model selection in the workflow is independent of the backend `OLLAMA_MODEL` variable.
6. Save and activate/publish the imported workflow; use the production webhook URL shown in n8n. Example (shell; set `ALEX_KEY` privately first):

   ```sh
   curl -X POST http://localhost:5678/webhook/alex \
     -H "X-ALEX-Key: $ALEX_KEY" -H 'Content-Type: application/json' \
     -d '{"message":"/task add Finish lab report"}'
   curl -X POST http://localhost:5678/webhook/alex-personal \
     -H "X-ALEX-Key: $ALEX_KEY" -H 'Content-Type: application/json' \
     -d '{"message":"List my open tasks"}'
   ```

7. For public data enable `PUBLIC_API_TOOLS=true` in `.env` and run `docker compose up -d --force-recreate core`. For private connectors, see below. Start with only local tools enabled.

## Tool catalog

| Tool endpoint | Source | Result |
|---|---|---|
| tasks, brief | SQLite | Open tasks and counts |
| recall, note_keys | SQLite | Saved note or note keys |
| calculator, clock | Python | Arithmetic and IANA-zone time |
| read_page | [Obscura](docs/OBSCURA.md) | Approved public HTTPS page title, URL and text snapshot |
| research | Crossref | Paper metadata and DOI links |
| weather | Open-Meteo | Current city-coordinate weather |
| wiki | Wikipedia | Article titles and links |
| books | Open Library | Book metadata |
| github_repos | GitHub | Public software repository search |
| pubmed | NCBI PubMed | Matching publication identifiers and links |
| tech_news | Hacker News via Algolia | Technology story links |
| holidays | Nager.Date | Supported country holiday calendar |
| currency | Frankfurter | Latest published reference rates, not live quotes |
| gmail_labels | Gmail | Label metadata only |
| calendar_events | Google Calendar | Upcoming primary-calendar events |
| drive_files | Google Drive | Recent file names and metadata |
| todoist_tasks | Todoist | Task metadata |
| slack_channels | Slack | Visible channel names |
| github_my_repos | GitHub | Authenticated owner's repository metadata |

External tools are opt-in. API tools use fixed provider hosts. The optional browser uses a separate container and an exact list of approved page hosts. Provider data, availability, quotas, permissions and API versions vary. No private account is connected in the template.

### Private workspace setup (advanced)

Set `PRIVATE_API_TOOLS=true` and add your own authorized access tokens to `.env`. Keep them local. Recreate `core`; never share an environment file containing credentials. `GOOGLE_READ_TOKEN` is a short-lived OAuth access token with only the scopes required for your selected Google services (Gmail labels, Calendar read-only, Drive metadata read-only); this preview does not implement refresh. `TODOIST_READ_TOKEN`, `SLACK_READ_TOKEN`, and `GITHUB_READ_TOKEN` are optional bearer tokens. Use read-only access where offered, with the smallest available permissions. Some Todoist personal tokens have wider permissions; the code only issues GET requests, but token scope remains the operator's responsibility. Slack needs `channels:read` and optionally `groups:read`; GitHub requires repository visibility/metadata permissions. Missing/expired tokens and API errors return a failure. No email content, file content, or messages are retrieved. Do not connect private tools to remote models or public MCP services without informed consent and appropriate controls.

### MCP extension

Import `alex-mcp.json` only if you operate or trust an MCP server. The placeholder `https://example.invalid/mcp` is intentionally unusable. In the MCP Client Tool node, set your server endpoint, transport and credential; use the selected-tool option and explicitly allow only known read-only tools. Inspect the tools before activating and remove any write/shell/file-management capabilities. Node options can differ between n8n versions. The native MCP workflow is an unverified configuration example, not a deployed MCP server or a claim of working app integrations.

- [n8n MCP Client Tool reference](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolmcp/)
- [n8n documentation](https://docs.n8n.io/)

## Explicit commands

| Command | Effect |
|---|---|
| `/help` | Show available commands |
| `/browse HTTPS_URL` | Read one approved page with [Obscura](docs/OBSCURA.md) |
| `/task add TITLE` | Save a task |
| `/tasks` or `/brief` | List open tasks or counts |
| `/done ID` | Complete a task |
| `/remember KEY=VALUE` | Save or replace a note |
| `/recall KEY` | Read a note |
| `/forget KEY` | Delete a note |
| `/ask QUESTION` | Optional model response |
| `/draft REQUEST` | Optional text draft only, never sent |

## Reuse, customize and contribute

Download any JSON in `workflows/` and use n8n's Import from File option. These workflows require the included Python backend at `http://core:8080`, or an equivalent local deployment; change that URL if hosting elsewhere. For a new tool, add a bounded endpoint in `backend/tools.py`, add tests, then create an HTTP Request Tool node using the fixed URL and explicit `$fromAI()` arguments. Connect the `ai_tool` port to the appropriate agent. Keep private and public capabilities separate. Export without credentials, execution data or real user records. The original project files are MIT licensed; n8n, models and other dependencies have their own licenses.

## Testing and safety

```sh
python -m unittest discover -s tests -v
```

Tests cover local persistence, HTTP endpoints, argument validation, mock API responses and graph consistency. They do not exercise Docker, real model inference, live APIs or n8n runtime. Before publishing your own demo, import and execute workflows against test accounts and inspect logs; confirm invalid webhook credentials are rejected. Use a unique n8n encryption key and webhook credential. The backend trusts the private Compose network; never publish its port or attach untrusted containers. Private/public flags default off. The private HTTP client refuses redirects; the public client uses fixed initial destinations but trusts provider redirects. No production-grade rate limiting, multi-tenancy, audit log or secret rotation is implemented. Treat tool responses as untrusted content. For MCP, human approval must be separately configured if any mutating tool is introduced. No automated external account writes are included. SQLite data is not encrypted at rest by this project; avoid sensitive notes and protect the host/volumes.

## Roadmap

- Live integration tests with supported n8n and Ollama versions
- Central dispatcher for specialized agents with a clear data-sharing policy
- Native OAuth credentials and token refresh; human approval for external actions
- Telegram and voice interface; accessible futuristic dashboard
- Actual execution screenshots and demo recordings after successful local tests

## License

MIT for original project files. ALEX is a provisional independent project name; no affiliation with Marvel, Amazon, n8n or any API provider is implied. Name availability has not been checked.
