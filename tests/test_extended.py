import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from backend.app import Core
from backend.tools import run_tool, private_json

ROOT = Path(__file__).resolve().parents[1]

class ExtendedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.core = Core(Path(self.tmp.name)/'db')
    def tearDown(self): self.tmp.cleanup()
    def test_public_adapters(self):
        cases = [
            ('wiki', {'query':'math'}, {'query':{'search':[{'title':'Math','pageid':1}]}}, 'Wikipedia'),
            ('books', {'query':'math'}, {'docs':[{'title':'Math','key':'/works/OL1W'}]}, 'Open Library'),
            ('github_repos', {'query':'math'}, {'items':[{'full_name':'demo/math','html_url':'https://github.com/demo/math','stargazers_count':1}]}, 'GitHub'),
            ('pubmed', {'query':'math'}, {'esearchresult':{'idlist':['123']}}, 'PubMed'),
            ('tech_news', {'query':'math'}, {'hits':[{'title':'Math','objectID':'123'}]}, 'Hacker News via Algolia'),
            ('holidays', {'country':'IN','year':'2027'}, [{'date':'2027-01-01','name':'Example'}], 'Nager.Date'),
            ('currency', {'base':'USD','target':'INR'}, {'date':'2026-12-14','rates':{'INR':90}}, 'Frankfurter'),
        ]
        for name,args,payload,source in cases:
            with self.subTest(name=name), patch('backend.tools.public_json',return_value=payload):
                out=run_tool(self.core,name,args)
                self.assertTrue(out['ok'],out); self.assertEqual(out['data']['source'],source)
    def test_public_input_limits(self):
        for name,args in [('wiki',{'query':''}),('holidays',{'country':'../../','year':'2027'}),('currency',{'base':'USD','target':'USD'})]:
            with self.subTest(name=name), patch('backend.tools.public_json') as req:
                self.assertFalse(run_tool(self.core,name,args)['ok']); req.assert_not_called()
    def test_private_adapters(self):
        cases={
            'gmail_labels':{'labels':[{'id':'A','name':'Inbox'}]},
            'calendar_events':{'items':[{'summary':'Test'}]},
            'drive_files':{'files':[{'name':'Test'}]},
            'todoist_tasks':{'results':[{'id':'1','content':'Test'}]},
            'slack_channels':{'channels':[{'id':'1','name':'test'}]},
            'github_my_repos':[{'full_name':'demo/test','private':True,'html_url':'https://github.com/demo/test'}],
        }
        for name,payload in cases.items():
            with self.subTest(name=name), patch('backend.tools.private_json',return_value=payload):
                out=run_tool(self.core,name,{}); self.assertTrue(out['ok'],out); self.assertEqual(len(out['data']['results']),1)
    def test_private_opt_in(self):
        with patch.dict('os.environ',{'PRIVATE_API_TOOLS':'false','GOOGLE_READ_TOKEN':'fake'}), patch('urllib.request.build_opener') as req:
            self.assertFalse(run_tool(self.core,'gmail_labels',{})['ok']); req.assert_not_called()
    def test_private_missing_credential(self):
        with patch.dict('os.environ',{'PRIVATE_API_TOOLS':'true','GOOGLE_READ_TOKEN':''}), patch('urllib.request.build_opener') as req:
            self.assertFalse(run_tool(self.core,'gmail_labels',{})['ok']); req.assert_not_called()
    def test_workflow_graphs(self):
        workflows = sorted((ROOT / 'workflows').glob('*.json'))
        required_workflows = {
            'alex-agent.json', 'alex-core.json', 'alex-daily.json',
            'alex-developer.json', 'alex-mcp.json', 'alex-personal.json',
            'alex-research.json', 'alex-telegram.json', 'alex-workspace.json',
        }
        self.assertLessEqual(required_workflows, {p.name for p in workflows})
        paths=set(); tools=set()
        for p in workflows:
            w=json.loads(p.read_text()); self.assertFalse(w['active']); self.assertEqual(w.get('pinData'),{})
            names={n['name'] for n in w['nodes']}; self.assertEqual(len(names),len(w['nodes']))
            for n in w['nodes']:
                self.assertNotIn('credentials',n)
                if n['type']=='n8n-nodes-base.webhook':
                    self.assertEqual(n['parameters']['authentication'],'headerAuth'); path=n['parameters']['path']; self.assertNotIn(path,paths); paths.add(path)
                if n['type']=='n8n-nodes-base.httpRequestTool': tools.add(n['parameters']['url'])
            for source,edges in w['connections'].items():
                self.assertIn(source,names)
                for groups in edges.values():
                    for group in groups:
                        for edge in group: self.assertIn(edge['node'],names)
        required_tools = {
            'books', 'brief', 'calculator', 'calendar_events', 'clock',
            'currency', 'drive_files', 'github_my_repos', 'github_repos',
            'gmail_labels', 'holidays', 'note_keys', 'pubmed', 'recall',
            'research', 'slack_channels', 'tasks', 'tech_news',
            'todoist_tasks', 'weather', 'wiki',
        }
        self.assertLessEqual(
            {'http://core:8080/v1/tools/' + name for name in required_tools},
            tools,
        )
    def test_private_graph_separation(self):
        for filename,allowed in [('alex-personal.json',{'tasks','brief','recall','note_keys','calculator','clock'}),('alex-workspace.json',{'gmail_labels','calendar_events','drive_files','todoist_tasks','slack_channels','github_my_repos','calculator','clock'})]:
            w=json.loads((ROOT/'workflows'/filename).read_text())
            endpoints={n['parameters']['url'].rsplit('/',1)[-1] for n in w['nodes'] if n['type']=='n8n-nodes-base.httpRequestTool'}
            self.assertEqual(endpoints,allowed)
