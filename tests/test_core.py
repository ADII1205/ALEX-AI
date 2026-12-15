import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
from backend.app import Core, make_handler

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / 'test.db'
        self.core = Core(self.db)
    def tearDown(self):
        self.tmp.cleanup()
    def test_tasks_persist_and_complete(self):
        task = self.core.dispatch('/task add Study pharmacology')
        self.assertTrue(task['ok'])
        other = Core(self.db)
        self.assertEqual(other.dispatch('/tasks')['data']['open_count'],1)
        self.assertTrue(other.dispatch('/done 1')['ok'])
        self.assertEqual(self.core.dispatch('/brief')['data']['completed_count'],1)
        self.assertFalse(other.dispatch('/done 1')['ok'])
    def test_memory_lifecycle(self):
        self.assertTrue(self.core.dispatch('/remember topic=n8n')['ok'])
        self.assertEqual(Core(self.db).dispatch('/recall topic')['message'],'n8n')
        self.assertTrue(self.core.dispatch('/remember topic=python')['ok'])
        self.assertEqual(self.core.dispatch('/recall topic')['message'],'python')
        self.assertTrue(self.core.dispatch('/forget topic')['ok'])
        self.assertFalse(self.core.dispatch('/recall topic')['ok'])
    def test_validation(self):
        for cmd in (None, '', 123, 'x'*4001, '/done -1', '/task add', '/remember bad key=x', '/remember a=', '/unknown'):
            self.assertFalse(self.core.dispatch(cmd)['ok'],cmd)
    def test_sql_is_data(self):
        title="'; DROP TABLE tasks; --"
        self.assertTrue(self.core.dispatch('/task add '+title)['ok'])
        self.assertEqual(self.core.dispatch('/tasks')['data']['tasks'][0]['title'],title)
    def test_ai_disabled(self):
        self.assertFalse(self.core.dispatch('/ask hello')['ok'])
    def test_ai_mock_is_text_only(self):
        core = Core(self.db, lambda text,draft: f'{draft}:{text}')
        response = core.dispatch('/draft email')
        self.assertEqual(response['message'],'True:email')
        self.assertFalse(response['data']['executed'])
        self.assertEqual(core.dispatch('/brief')['data']['open_count'],0)
    def test_model_failure(self):
        def broken(*args): raise OSError('offline')
        self.assertFalse(Core(self.db,broken).dispatch('/ask hello')['ok'])
    def test_http(self):
        server = ThreadingHTTPServer(('127.0.0.1',0),make_handler(self.core))
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{server.server_port}/v1/command'
            req = urllib.request.Request(url,data=b'{"message":"/task add Demo"}',headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req, timeout=3) as res:
                self.assertTrue(json.load(res)['ok'])
        finally:
            server.shutdown(); server.server_close(); thread.join()
    def test_workflow_structure(self):
        w = json.loads((Path(__file__).resolve().parents[1]/'workflows/alex-core.json').read_text())
        self.assertFalse(w['active'])
        self.assertEqual(w['nodes'][0]['parameters']['authentication'],'headerAuth')
        names={n['name'] for n in w['nodes']}
        for source, edges in w['connections'].items():
            self.assertIn(source,names)
            for edge in edges['main'][0]: self.assertIn(edge['node'],names)

if __name__ == '__main__': unittest.main()
