"""ALEX core: explicit commands, local persistence, optional Ollama."""
import json
from contextlib import contextmanager
import os
import re
import sqlite3
import urllib.request
import urllib.error
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
try:
    from .tools import run_tool
except ImportError:
    from tools import run_tool
from urllib.parse import urlsplit, parse_qs


def result(ok, intent, message, **data):
    return {'ok': ok, 'intent': intent, 'message': message, 'data': data}


class Core:
    def __init__(self, db, model=None):
        self.db = str(db)
        self.model = model
        Path(self.db).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript('''CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS memory(key TEXT PRIMARY KEY, value TEXT NOT NULL);''')

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def dispatch(self, message):
        if not isinstance(message, str) or not message.strip() or len(message) > 4000:
            return result(False, 'validation', 'Provide a nonempty message of at most 4000 characters.')
        cmd, _, arg = message.strip().partition(' ')
        cmd, arg = cmd.lower(), arg.strip()
        if cmd == '/help':
            return result(True, 'help', 'Commands: /task add TITLE, /tasks, /done ID, /remember KEY=VALUE, /recall KEY, /forget KEY, /brief, /browse HTTPS_URL, /ask QUESTION, /draft REQUEST.')
        if cmd == '/browse':
            page = run_tool(self, 'read_page', {'url': arg})
            if not page['ok']:
                return result(False, 'browse', page['error'])
            return result(True, 'browse', 'Public page snapshot from Obscura.', **page['data'])
        if cmd == '/task':
            action, _, title = arg.partition(' ')
            if action.lower() != 'add' or not title.strip() or len(title.strip()) > 250:
                return result(False, 'task.add', 'Usage: /task add TITLE (1–250 characters).')
            with self.connect() as conn:
                cur = conn.execute('INSERT INTO tasks(title,created_at) VALUES (?,?)', (title.strip(), datetime.now(timezone.utc).isoformat()))
                return result(True, 'task.add', 'Task added.', id=cur.lastrowid, title=title.strip())
        if cmd in ('/tasks', '/brief'):
            with self.connect() as conn:
                rows = [dict(r) for r in conn.execute('SELECT id,title,done FROM tasks WHERE done=0 ORDER BY id LIMIT 100')]
                total = conn.execute('SELECT count(*) FROM tasks WHERE done=0').fetchone()[0]
                count = conn.execute('SELECT count(*) FROM tasks WHERE done=1').fetchone()[0]
            return result(True, cmd[1:], f'{total} open task(s).', tasks=rows, open_count=total, completed_count=count, truncated=total > 100)
        if cmd == '/done':
            if not re.fullmatch(r'[1-9][0-9]{0,17}', arg):
                return result(False, 'task.done', 'Usage: /done ID')
            with self.connect() as conn:
                cur = conn.execute('UPDATE tasks SET done=1 WHERE id=? AND done=0', (int(arg),))
                return result(bool(cur.rowcount), 'task.done', 'Task completed.' if cur.rowcount else 'No open task with that ID.')
        if cmd in ('/remember', '/recall', '/forget'):
            key, sep, value = arg.partition('=') if cmd == '/remember' else (arg, '', '')
            key, value = key.strip().lower(), value.strip()
            if not re.fullmatch(r'[a-z0-9_-]{1,64}', key):
                return result(False, 'memory', 'Use a 1–64 character key: letters, numbers, underscores or hyphens.')
            with self.connect() as conn:
                if cmd == '/remember':
                    if not sep or not value or len(value) > 1000:
                        return result(False, 'memory.write', 'Usage: /remember KEY=VALUE (up to 1000 characters).')
                    conn.execute('INSERT INTO memory VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (key,value))
                    return result(True, 'memory.write', 'Note saved.', key=key)
                if cmd == '/forget':
                    cur = conn.execute('DELETE FROM memory WHERE key=?', (key,))
                    return result(bool(cur.rowcount), 'memory.delete', 'Note deleted.' if cur.rowcount else 'Note not found.')
                row = conn.execute('SELECT value FROM memory WHERE key=?', (key,)).fetchone()
                return result(bool(row), 'memory.read', row['value'] if row else 'Note not found.', key=key)
        if cmd in ('/ask', '/draft'):
            if not arg:
                return result(False, 'ai', 'Enter a question or draft request.')
            if not self.model:
                return result(False, 'ai', 'AI model is not configured. See the optional Ollama setup in README.')
            try:
                answer = self.model(arg, cmd == '/draft')
                return result(True, cmd[1:], answer, generated=True, executed=False)
            except (OSError, ValueError, KeyError, TypeError):
                return result(False, 'ai', 'Model unavailable or invalid response. Check Ollama and model configuration.')
        return result(False, 'unknown', 'Unknown command. Use /help. Natural-language AI requests start with /ask or /draft.')


def ollama_model(prompt, draft):
    url = os.environ.get('OLLAMA_URL', 'http://ollama:11434').rstrip('/') + '/api/chat'
    body = {'model': os.environ.get('OLLAMA_MODEL', 'qwen2.5:3b'), 'stream': False,
            'messages': [{'role':'system','content': 'You are ALEX, a personal assistant. Produce a text draft only; never claim actions were executed.' if draft else 'You are ALEX, a helpful assistant. Answer in text. You have no tools or live web access; never claim to execute actions.'}, {'role':'user','content':prompt}]}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type':'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=90) as res:
        answer = json.loads(res.read(2_000_000))['message']['content']
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError('Empty model reply')
    return answer


def make_handler(core):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path.startswith('/v1/tools/'):
                if len(self.path) > 2048: return self.reply(400, {'ok':False})
                name = parsed.path.removeprefix('/v1/tools/')
                args = {k:v[0] for k,v in parse_qs(parsed.query).items()}
                try: return self.reply(200, run_tool(core, name, args))
                except sqlite3.Error: return self.reply(200, {'ok':False,'error':'Storage operation failed'})
            self.reply(200, {'ok':True, 'service':'alex'}) if parsed.path == '/health' else self.reply(404, {'ok':False})
        def do_POST(self):
            if self.path != '/v1/command':
                return self.reply(404, {'ok':False})
            try:
                size = int(self.headers.get('Content-Length','0'))
                if not 0 < size <= 65536:
                    raise ValueError('size')
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict):
                    raise ValueError('object')
            except (ValueError, UnicodeError):
                return self.reply(400, result(False,'validation','Invalid or oversized JSON body.'))
            try:
                self.reply(200, core.dispatch(payload.get('message')))
            except sqlite3.Error:
                self.reply(200, result(False,'storage','Storage operation failed.'))
        def log_message(self, fmt, *args):
            pass  # Do not log user prompts.
    return Handler


if __name__ == '__main__':
    core = Core(os.environ.get('ALEX_DB','data/core.db'), ollama_model if os.environ.get('AI_ENABLED','false').lower() == 'true' else None)
    ThreadingHTTPServer((os.environ.get('ALEX_BIND','127.0.0.1'), 8080), make_handler(core)).serve_forever()
