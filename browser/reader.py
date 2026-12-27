"""Private, single-user ALEX adapter for Obscura's line-delimited MCP transport."""
import asyncio
import json
import os
import re
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

VERSION = "2024-11-05"
MAX_TEXT = 4000
TIMEOUT = 22
COMMAND = ("obscura", "mcp")


def allowed(url):
    """Match a plain HTTPS authority exactly. Obscura also checks network destinations."""
    if not isinstance(url, str) or not 1 <= len(url) <= 1024:
        return False
    if not url.isascii() or re.search(r"[\x00-\x20\x7f\\#]", url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    host = parts.netloc.lower()
    hosts = {h.strip().lower() for h in os.getenv("OBSCURA_ALLOWED_HOSTS", "").split(",")}
    return (parts.scheme == "https" and host in hosts and
            bool(re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}", host)) and
            not host.endswith((".local", ".localhost", ".internal", ".home.arpa")))


async def request(proc, seq, method, params):
    msg = {"jsonrpc": "2.0", "method": method, "params": params}
    if seq is not None:
        msg["id"] = seq
    proc.stdin.write(json.dumps(msg).encode() + b"\n")
    await proc.stdin.drain()
    if seq is None:
        return
    reply = json.loads(await proc.stdout.readline())
    if (reply.get("jsonrpc") != "2.0" or reply.get("id") != seq or "error" in reply
            or not isinstance(reply.get("result"), dict) or reply["result"].get("isError")):
        raise ValueError("MCP failure")
    return reply["result"]


async def snapshot(url):
    # Never share browser state or pass the parent's credentials, proxies or network overrides.
    with tempfile.TemporaryDirectory() as home:
        proc = await asyncio.create_subprocess_exec(
            *COMMAND, cwd=home, env={"PATH": os.defpath + ":/usr/local/bin", "HOME": home},
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, limit=65536)
        try:
            async with asyncio.timeout(TIMEOUT):
                hello = await request(proc, 1, "initialize", {
                    "protocolVersion": VERSION, "capabilities": {},
                    "clientInfo": {"name": "alex", "version": "0.3.0"}})
                if hello.get("protocolVersion") != VERSION:
                    raise ValueError("Unsupported MCP version")
                await request(proc, None, "notifications/initialized", {})
                await request(proc, 2, "tools/call", {
                    "name": "browser_navigate", "arguments": {"url": url, "waitUntil": "load"}})
                result = await request(proc, 3, "tools/call", {
                    "name": "browser_snapshot", "arguments": {"max_chars": MAX_TEXT}})
                block = result["content"][0]
                if block["type"] != "text":
                    raise ValueError("Expected a text snapshot")
                header, _, body = block["text"].partition("\n\n")
                first, _, second = header.partition("\n")
                final = first.removeprefix("URL: ")
                # The pinned release clips URL metadata at 256 characters.
                if (not first.startswith("URL: ") or len(final) >= 256 or not allowed(final)
                        or not second.startswith("Title: ") or not body.strip()):
                    raise ValueError("Missing content or invalid destination")
                return {"url": final, "title": second[7:][:256], "text": body[:MAX_TEXT]}
        finally:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
            # Drain a full pipe even if the MCP line exceeded the read limit.
            await proc.communicate()


class Reader(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def do_POST(self):
        if self.path != "/read":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048 or self.headers.get_content_type() != "application/json":
                raise ValueError()
            url = json.loads(self.rfile.read(size))["url"]
            if not allowed(url):
                raise ValueError()
        except (ValueError, TypeError, KeyError, RecursionError):
            return self.send_error(400)
        try:
            payload = json.dumps(asyncio.run(snapshot(url))).encode()
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
            return self.send_error(502)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass  # Never log user URLs or page contents.


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8081), Reader).serve_forever()
