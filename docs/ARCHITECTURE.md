# Architecture and trust boundaries

See the README for the graph and setup. ALEX separates four execution paths:

1. The explicit command gateway can mutate local SQLite data in response to authenticated user commands. The optional text model receives only the explicit question/draft text; no shell or external write tools. The optional `/browse` command passes only its URL to the [isolated Obscura reader](OBSCURA.md).
2. The public agent and public specialists have access only to public research/utility APIs. Network tools are opt-in. Only the research specialist exposes `read_page`. Its URL comes from a single link in the original message. The browser process runs in a separate container with no shared volumes, private tokens or published ports. Results contain source identifiers and links, not verified clinical or financial recommendations.
3. The personal agent can read local tasks and saved notes. The private workspace agent can read bounded metadata from opted-in accounts. Neither includes a public search or MCP tool. The local model must remain private.
4. The MCP template has no private tools. Its endpoint is a placeholder; use trusted servers and restrict to read-only tools.

Every workflow has a distinct header-authenticated webhook. Each is inactive until the operator configures credentials and activates it. The seven AI agent workflows are independent endpoints, not a master/sub-agent hierarchy yet. Python validates and routes fixed endpoint names and input arguments. SQLite persists tasks and notes. API tokens are supplied by the operator, never included in workflow JSON. The Python backend is accessible only on the Compose network; it has no independent auth and must not be exposed.

Threats remaining: malicious tool outputs, prompt injection, unreliable local model behavior, provider failures, compromised local containers, metadata disclosure, incomplete scope limitations and lack of production rate limiting. The templates do not make those problems disappear. Validate real runtime behavior and keep the instance local.
