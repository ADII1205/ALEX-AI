import json
import tempfile
import unittest
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from backend.app import Core, make_handler
from backend.tools import calculate, run_tool

class ToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.core=Core(Path(self.tmp.name)/'db')
    def tearDown(self): self.tmp.cleanup()
    def test_calculator(self): self.assertEqual(calculate('(12+3)*2/5'),6)
    def test_calculator_rejects_code(self):
        for x in ['__import__("os")','2**9999','[1,2]','1/0','1e99','True']:
            with self.subTest(x=x), self.assertRaises((ValueError,ArithmeticError)): calculate(x)
    def test_tasks(self):
        self.core.dispatch('/task add demo')
        self.assertEqual(run_tool(self.core,'tasks',{})['data']['open_count'],1)
        self.assertEqual(run_tool(self.core,'brief',{})['data']['completed_count'],0)
    def test_notes(self):
        self.core.dispatch('/remember demo=test')
        self.assertEqual(run_tool(self.core,'recall',{'key':'demo'})['data']['value'],'test')
        self.assertEqual(run_tool(self.core,'note_keys',{})['data']['keys'],['demo'])
    def test_no_mutating_tool(self):
        self.assertFalse(run_tool(self.core,'task.add',{'title':'bad'})['ok'])
        self.assertFalse(run_tool(self.core,'recall',{'key':'x /task add demo'})['ok'])
        self.assertEqual(self.core.dispatch('/tasks')['data']['open_count'],0)
    def test_clock(self):
        self.assertTrue(run_tool(self.core,'clock',{'timezone':'Asia/Kolkata'})['ok'])
        self.assertFalse(run_tool(self.core,'clock',{'timezone':'bad-zone'})['ok'])
    def test_network_disabled(self):
        with patch.dict('os.environ',{'PUBLIC_API_TOOLS':'false'}):
            self.assertFalse(run_tool(self.core,'research',{'query':'pharmacology'})['ok'])
    def test_research_mock(self):
        with patch('backend.tools.public_json',return_value={'message':{'items':[{'title':['Example'],'DOI':'10.1234/test','URL':'https://doi.org/10.1234/test'}]}}):
            self.assertEqual(run_tool(self.core,'research',{'query':'test'})['data']['papers'][0]['title'],'Example')
    def test_weather_mock(self):
        with patch('backend.tools.public_json',return_value={'current':{'temperature_2m':20}}):
            self.assertTrue(run_tool(self.core,'weather',{'latitude':'18','longitude':'73'})['ok'])
            self.assertFalse(run_tool(self.core,'weather',{'latitude':'999','longitude':'73'})['ok'])
    def test_http_tool(self):
        server = ThreadingHTTPServer(('127.0.0.1',0),make_handler(self.core))
        thread = threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            base=f'http://127.0.0.1:{server.server_port}/v1/tools/'
            with urllib.request.urlopen(base+'calculator?expression=12%2B3',timeout=3) as r:
                self.assertEqual(json.load(r)['data']['value'],15)
            with urllib.request.urlopen(base+'task.add?title=not_allowed',timeout=3) as r:
                self.assertFalse(json.load(r)['ok'])
        finally:
            server.shutdown(); server.server_close(); thread.join()
    def test_agent_graph(self):
        w=json.loads((Path(__file__).resolve().parents[1]/'workflows/alex-agent.json').read_text())
        self.assertFalse(w['active']); names={n['name'] for n in w['nodes']}
        self.assertEqual(len(names),15)
        self.assertEqual(sum('ai_tool' in v for v in w['connections'].values()),11)
        for source,edges in w['connections'].items():
            self.assertIn(source,names)
            for groups in edges.values():
                for group in groups:
                    for edge in group: self.assertIn(edge['node'],names)
