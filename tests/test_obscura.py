"""Offline checks exercise both ALEX HTTP routes and an isolated MCP subprocess."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from contextlib import contextmanager
from http.server import HTTPServer
from pathlib import Path
from unittest.mock import patch

from backend.app import Core, make_handler
from backend.tools import run_tool
from browser import reader

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = json.loads((ROOT / 'workflows/alex-research.json').read_text())
URL = 'https://example.com/'

# The stub checks the wire format and fails if the caller sends extra tool calls or secrets.
MCP_STUB = r"""
import json, os, sys, time
assert 'GOOGLE_READ_TOKEN' not in os.environ
assert 'OBSCURA_ALLOW_PRIVATE_NETWORK' not in os.environ
assert not os.path.exists('session')
open('session','w').close()
for seq, method in [(1,'initialize'), (None,'notifications/initialized'), (2,'tools/call'), (3,'tools/call')]:
    req = json.loads(input())
    assert req['jsonrpc'] == '2.0' and req['method'] == method and req.get('id') == seq
    if seq is None:
        assert 'id' not in req
        continue
    if seq == 1:
        assert req['params']['protocolVersion'] == '2024-11-05'
        result = {'protocolVersion':'2024-11-05','capabilities':{'tools':{}}}
    if seq == 2:
        assert req['params']['name'] == 'browser_navigate'
        url = req['params']['arguments']['url']
        assert url.startswith('https://example.com/')
        if url.endswith('timeout'): time.sleep(10)
        if url.endswith('big'): print('a' * 1000000, flush=True)
        if url.endswith('bad'): seq = 7
        result = {'content':[{'type':'text','text':'Navigated'}], 'isError':url.endswith('error')}
    if seq == 3:
        assert req['params'] == {'name':'browser_snapshot','arguments':{'max_chars':4000}}
        if url.endswith('redirect'): url = 'https://other.test/'
        body = 'Example Domain' if not url.endswith('long') else 'A' * 5000
        result = {'content':[{'type':'text','text':f'URL: {url}\nTitle: Example\n\n{body}'}]}
    print(json.dumps({'jsonrpc':'2.0','id':seq,'result':result}), flush=True)
"""


@contextmanager
def serve(handler):
    with HTTPServer(('127.0.0.1', 0), handler) as http:
        thread = threading.Thread(target=http.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{http.server_port}'
        finally:
            http.shutdown()
            thread.join()


class ObscuraTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True), patch('urllib.request.build_opener') as client:
            self.assertFalse(run_tool(None, 'read_page', {'url': URL})['ok'])
            self.assertFalse(reader.allowed(URL))
            client.assert_not_called()

    def test_exact_https_hosts(self):
        hosts = 'Example.com, localhost,127.0.0.1,example.local,core,abc.internal,*.test'
        with patch.dict(os.environ, OBSCURA_ALLOWED_HOSTS=hosts):
            self.assertTrue(reader.allowed(URL + 'news?q=india'))
            for url in ['http://example.com', 'file:///etc/hosts', 'https://127.0.0.1',
                        'https://[::1]', 'https://localhost', 'https://example.local', 'https://core',
                        'https://abc.internal', 'https://sub.example.com', 'https://example.com.evil.org',
                        'https://x@example.com', 'https://example.com:443', 'https://a.test',
                        'https://evil.org\\@example.com', URL + '\n', URL + '#token', URL + 'x'*1025, None]:
                with self.subTest(url=url):
                    self.assertFalse(reader.allowed(url))

    @contextmanager
    def browser(self):
        env = {'OBSCURA_ENABLED': 'true', 'OBSCURA_ALLOWED_HOSTS': 'example.com',
               'OBSCURA_ALLOW_PRIVATE_NETWORK': '1', 'GOOGLE_READ_TOKEN': 'dummy'}
        with patch.dict(os.environ, env), patch.object(reader, 'COMMAND', (sys.executable, '-c', MCP_STUB)), \
                serve(reader.Reader) as endpoint, patch('backend.tools.OBSCURA_READER', endpoint + '/read'):
            yield

    def test_command_and_research_tool_read_fresh_pages(self):
        with self.browser(), tempfile.TemporaryDirectory() as root:
            core = Core(Path(root) / 'db')
            with serve(make_handler(core)) as api:
                req = urllib.request.Request(api + '/v1/command', data=json.dumps({'message': '/browse '+URL}).encode())
                with urllib.request.urlopen(req, timeout=5) as response:
                    page = json.load(response)
                self.assertTrue(page['ok'], page)
                self.assertEqual(page['data'], {'url':URL, 'source':'Obscura', 'title':'Example', 'text':'Example Domain'})
                with urllib.request.urlopen(api + '/v1/tools/read_page?url=' + URL + 'long', timeout=5) as response:
                    tool = json.load(response)
                self.assertEqual(len(tool['data']['text']), 4000)

    def test_refuse_unapproved_destination_before_launch(self):
        with self.browser(), patch('browser.reader.snapshot') as launch:
            result = run_tool(None, 'read_page', {'url':'https://other.test/'})
            self.assertFalse(result['ok'])
            self.assertIn('OBSCURA_ALLOWED_HOSTS', result['error'])
            launch.assert_not_called()

    def test_mcp_errors_closed_and_redacted(self):
        with self.browser():
            for path in ['error', 'bad', 'redirect', 'big', 'timeout']:
                with self.subTest(path=path), patch.object(reader, 'TIMEOUT', 0.2 if path == 'timeout' else 3):
                    result = run_tool(None, 'read_page', {'url':URL + path})
                    self.assertFalse(result['ok'])
                    self.assertNotIn(URL, result['error'])

    def test_research_only(self):
        for file in (ROOT / 'workflows').glob('*.json'):
            w = json.loads(file.read_text())
            tools = [n for n in w['nodes'] if n['parameters'].get('url', '').endswith('/read_page')]
            self.assertEqual(len(tools), int(file.name == 'alex-research.json'), file.name)
        tool = next(n for n in WORKFLOW['nodes'] if n['name'] == 'read_page')
        self.assertEqual(tool['parameters']['url'], 'http://core:8080/v1/tools/read_page')
        self.assertEqual(tool['parameters']['queryParameters']['parameters'],
                         [{'name':'url', 'value':"={{ $('Validate Request').first().json.pageUrl }}"}])
        self.assertEqual(WORKFLOW['connections']['read_page']['ai_tool'][0][0]['node'], 'ALEX Agent')

    @unittest.skipUnless(shutil.which('node'), 'requires Node.js for n8n code')
    def test_only_user_link_reaches_tool(self):
        code = next(n for n in WORKFLOW['nodes'] if n['name'] == 'Validate Request')['parameters']['jsCode']
        program = """const run = new Function('$input', process.argv[1]);
const inputs = ['summarize https://example.com/.', 'no links', 'https://a.com https://b.com'];
console.log(JSON.stringify(inputs.map(message => run({first:()=>({json:{body:{message}}})})[0].json.pageUrl)));"""
        result = subprocess.check_output(['node', '-e', program, code], text=True, timeout=5)
        self.assertEqual(json.loads(result), [URL, '', ''])
