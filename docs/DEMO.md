# Manual smoke-test checklist

These are suggested tests, not recorded results. Configure a local instance using the README.

- Confirm the gateway rejects missing/incorrect header credentials.
- Add a task using `/task add demo`, list it using `/tasks`, complete it and verify persistence after restart.
- Save a nonsensitive note, retrieve it from the personal agent, then delete it through the core gateway.
- Ask the public agent to calculate `(12+3)*2/5` and compare the answer with 6.
- With public API tools disabled, ask for papers; verify an error rather than fabricated results. Enable public tools and check returned source links manually.
- Configure private credentials for a test account only. Ask the workspace agent to list calendar events or file metadata; verify against the account. Check expired token behavior.
- Configure the MCP sample against a controlled read-only server; verify the selected-tool list and successful tool calls before any real use.
- Confirm no exported workflow contains credential values, pinned execution data or test account data. Record actual screenshots only after passing these checks.
