# Read a public page with Obscura

ALEX uses a fresh [Obscura](https://github.com/h4ckf0r0day/obscura) process to load one public HTTPS link per request. The command returns the final URL, title and up to 4,000 characters of page text and control labels. Some pages return a consent screen or an empty snapshot. Check the source before relying on the result.

## Enable locally

Use Docker Compose v2 with Linux containers on x86-64 or ARM64. Follow the [base setup](../README.md#quick-start) to create your local `.env` and n8n credential. If you already use ALEX, keep your existing encryption key and volumes. Run from the project root.

```sh
docker compose -f docker-compose.yml -f docker-compose.obscura.yml up -d --build core obscura n8n
```

The overlay enables the reader independently of `AI_ENABLED` and `PUBLIC_API_TOOLS`. Include both files when recreating core. The first build downloads the official Obscura v0.2.9 Linux archive and verifies the pinned SHA-256 digest.

**Test before using n8n** with the following PowerShell command. It calls the running core, checks a rejected host and reads Example Domain.

```powershell
Get-Content -Raw tests/smoke_obscura.py | docker compose -f docker-compose.yml -f docker-compose.obscura.yml exec -T core python -
```

On macOS or Linux use the following command.

```sh
docker compose -f docker-compose.yml -f docker-compose.obscura.yml exec -T core python - < tests/smoke_obscura.py
```

## Use ALEX

- **Direct command.** Import [alex-core.json](../workflows/alex-core.json) if needed. Set Header Auth and publish it locally. Existing core workflows can use the command without another import. Send `/browse https://example.com/` as the message. The snapshot is in `data.text`. This route needs no model.
- **Research agent.** Start Ollama and download a tool-capable model as in the [quick start](../README.md#quick-start). Import the updated [alex-research.json](../workflows/alex-research.json), select your Header Auth and local Ollama credentials, and publish it in place of the old research workflow. Send one link, for example `Summarize https://example.com/ and cite the URL`, to `/webhook/alex-research`. The model decides whether to call `read_page`. The validation node takes the URL from the original message, so the model cannot substitute a different destination.

For example, in PowerShell with your private webhook secret already in `ALEX_KEY`, run the following.

```powershell
$headers = @{ 'X-ALEX-Key' = $env:ALEX_KEY }
$body = @{ message = '/browse https://example.com/' } | ConvertTo-Json
$response = Invoke-RestMethod -Method Post -Uri http://localhost:5678/webhook/alex -Headers $headers -ContentType 'application/json' -Body $body
$response.data
```

## Choose sources and understand the limits

The default approved hosts are `example.com`, `en.wikipedia.org`, `pubmed.ncbi.nlm.nih.gov` and `openlibrary.org`. Set `OBSCURA_ALLOWED_HOSTS` in `.env` to replace that list, then repeat the startup command. A blank value denies all hosts. Keep `example.com` for the smoke test. Use exact public DNS names without ports or wildcards. Use plain HTTPS URLs with no credentials, private information, signed links or fragments. Final URLs of 256 characters or more are rejected because the snapshot may clip them.

Only core and the reader share the browser network. Never publish their ports. The reader accepts a URL, starts `obscura mcp` over standard input/output, calls `browser_navigate` and `browser_snapshot`, and discards the process and temporary directory. The MCP deadline is 22 seconds. The reader serves one request at a time. It exposes no form, click, script evaluation, login or persistent session tools. Leave the generic MCP example unchanged.

Obscura executes page JavaScript with its default private-network protections. The list checks the requested host and the final snapshot host. It cannot prevent intermediate redirects or page subresources from contacting other public hosts. For strict outbound control use an egress firewall. Treat all page content as untrusted. A successful snapshot does not guarantee a successful HTTP status or accurate content.

## Disable

```sh
docker compose -f docker-compose.yml -f docker-compose.obscura.yml stop obscura
docker compose -f docker-compose.yml up -d --build --force-recreate core
```

The base configuration leaves browsing disabled. These commands preserve your n8n and SQLite volumes.
