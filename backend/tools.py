"""Bounded, read-only agent tools. No arbitrary URL, shell, or account writes."""
import ast
import json
import math
import operator
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Mod: operator.mod}

def calculate(expression):
    if not isinstance(expression, str) or not 0 < len(expression) <= 120:
        raise ValueError('Expression must be 1–120 characters')
    tree = ast.parse(expression.strip(), mode='eval')
    if sum(1 for _ in ast.walk(tree)) > 60:
        raise ValueError('Expression too complex')
    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            value = OPS[type(node.op)](walk(node.left), walk(node.right))
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            value = walk(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        else:
            raise ValueError('Use numbers, parentheses and + - * / % only')
        if abs(value) > 1e15 or not math.isfinite(value):
            raise ValueError('Result exceeds numeric limits')
        return value
    return walk(tree.body)

def public_json(base, params):
    if os.environ.get('PUBLIC_API_TOOLS', 'false').lower() != 'true':
        raise ValueError('Public API tools disabled by operator')
    url = base + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent':'ALEX/0.3 (personal research assistant)','Accept':'application/json'})
    with urllib.request.urlopen(req, timeout=12) as response:
        raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError('Response exceeds limit')
        return json.loads(raw)


# Credentials are operator-provided, not model-controlled. No redirects on authenticated calls.
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Redirect denied')


OBSCURA_READER = 'http://obscura:8081/read'


def read_page(url):
    """Send only a URL to the optional browser container. Never open it from core."""
    if os.getenv('OBSCURA_ENABLED', 'false').lower() != 'true':
        raise ValueError('Obscura is disabled. Start ALEX with docker-compose.obscura.yml.')
    if not isinstance(url, str) or not url.startswith('https://') or len(url) > 1024:
        raise ValueError('Provide one public HTTPS URL (up to 1024 characters).')
    req = urllib.request.Request(OBSCURA_READER, data=json.dumps({'url': url}).encode(),
                                 headers={'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=26) as response:
            raw = response.read(65537)
            if len(raw) > 65536:
                raise ValueError()
            data = json.loads(raw)
        fields = {'url': 255, 'title': 256, 'text': 4000}
        if any(not isinstance(data[k], str) or len(data[k]) > n for k, n in fields.items()):
            raise ValueError()
        if not data['url'].startswith('https://') or not data['text'].strip():
            raise ValueError()
        return {k: data[k] for k in fields}
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 400:
            raise ValueError('Use a public HTTPS URL on an approved OBSCURA_ALLOWED_HOSTS domain.') from None
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        pass
    raise ValueError('Obscura could not read the page. Check the service and destination.')


PRIVATE_SERVICES = {
    'gmail_labels': ('GOOGLE_READ_TOKEN','https://gmail.googleapis.com/gmail/v1/users/me/labels',{},lambda d:[{'id':r['id'],'name':r['name']} for r in d.get('labels',[])][:50]),
    'calendar_events': ('GOOGLE_READ_TOKEN','https://www.googleapis.com/calendar/v3/calendars/primary/events',{'maxResults':10,'singleEvents':'true','orderBy':'startTime'},lambda d:[{'summary':r.get('summary'),'start':r.get('start'),'end':r.get('end')} for r in d.get('items',[])]),
    'drive_files': ('GOOGLE_READ_TOKEN','https://www.googleapis.com/drive/v3/files',{'pageSize':20,'fields':'files(id,name,mimeType,modifiedTime),nextPageToken','q':'trashed = false','orderBy':'modifiedTime desc'},lambda d:d.get('files',[])),
    'todoist_tasks': ('TODOIST_READ_TOKEN','https://api.todoist.com/api/v1/tasks',{'limit':20},lambda d:[{'id':r['id'],'content':r.get('content'),'due':r.get('due')} for r in d.get('results',[])]),
    'slack_channels': ('SLACK_READ_TOKEN','https://slack.com/api/conversations.list',{'limit':20,'types':'public_channel,private_channel','exclude_archived':'true'},lambda d:[{'id':r['id'],'name':r['name']} for r in d.get('channels',[])]),
    'github_my_repos': ('GITHUB_READ_TOKEN','https://api.github.com/user/repos',{'per_page':20,'sort':'updated','affiliation':'owner'},lambda d:[{'name':r['full_name'],'private':r['private'],'url':r['html_url']} for r in d]),
}

def private_json(env,url,params):
    if os.environ.get('PRIVATE_API_TOOLS','false').lower() != 'true':
        raise ValueError('Private API tools disabled')
    token=os.environ.get(env,'')
    if not token or '\n' in token or '\r' in token: raise ValueError('Credential missing or invalid')
    params=dict(params)
    if 'calendar/v3' in url: params['timeMin']=datetime.now(timezone.utc).isoformat()
    req=urllib.request.Request(url+'?'+urllib.parse.urlencode(params),headers={'Authorization':'Bearer '+token,'Accept':'application/json','User-Agent':'ALEX/0.3'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as response:
        raw=response.read(1_000_001)
        if len(raw)>1_000_000: raise ValueError('Response exceeds limit')
        d=json.loads(raw)
        if isinstance(d,dict) and (d.get('ok') is False or 'error' in d): raise ValueError('Upstream error')
        return d

def run_tool(core, name, args):
    def ok(**data): return {'ok': True, 'tool': name, 'data': data}
    def err(message): return {'ok':False, 'tool':name, 'error':message}
    try:
        if name == 'read_page':
            try:
                page = read_page(args.get('url'))
            except ValueError as exc:
                return err(str(exc))
            return ok(source='Obscura', **page)
        if name in ('tasks', 'brief'):
            r = core.dispatch('/'+name)
            return ok(**r['data']) if r['ok'] else err(r['message'])
        if name == 'recall':
            key = args.get('key','')
            if not isinstance(key,str): return err('Invalid key')
            r = core.dispatch('/recall '+key)
            return ok(key=key, value=r['message']) if r['ok'] else err(r['message'])
        if name == 'note_keys':
            with core.connect() as conn:
                keys = [r[0] for r in conn.execute('SELECT key FROM memory ORDER BY key LIMIT 100')]
            return ok(keys=keys)
        if name == 'calculator': return ok(value=calculate(args.get('expression')))
        if name == 'clock':
            tz = args.get('timezone','UTC')
            if not isinstance(tz,str) or len(tz)>100: return err('Invalid timezone')
            return ok(time=datetime.now(timezone.utc).astimezone(ZoneInfo(tz)).isoformat(), timezone=tz)
        if name == 'research':
            q = args.get('query','').strip()
            if not 1 <= len(q) <= 180: return err('Query must be 1–180 characters')
            data = public_json('https://api.crossref.org/works',{'query.bibliographic':q,'rows':5,'select':'DOI,title,published,URL'})
            return ok(source='Crossref', papers=[{'title':(r.get('title') or [''])[0], 'doi':r.get('DOI'), 'url':r.get('URL'), 'published':r.get('published')} for r in data['message']['items']])
        if name == 'weather':
            lat, lon = float(args.get('latitude','')),float(args.get('longitude',''))
            if not -90 <= lat <= 90 or not -180 <= lon <= 180: return err('Coordinates out of range')
            data=public_json('https://api.open-meteo.com/v1/forecast', {'latitude':lat,'longitude':lon,'current':'temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m','timezone':'UTC'})
            return ok(source='Open-Meteo', current=data['current'], units=data.get('current_units',{}))

        if name in ('wiki', 'books', 'github_repos', 'pubmed', 'tech_news'):
            q = args.get('query','').strip()
            if not 1 <= len(q) <= 160: return err('Query must be 1–160 characters')
            if name == 'wiki':
                d=public_json('https://en.wikipedia.org/w/api.php',{'action':'query','list':'search','srsearch':q,'srlimit':5,'format':'json'})
                return ok(source='Wikipedia', results=[{'title':r['title'],'url':'https://en.wikipedia.org/?curid='+str(r['pageid'])} for r in d['query']['search']])
            if name == 'books':
                d=public_json('https://openlibrary.org/search.json',{'q':q,'limit':5,'fields':'key,title,author_name,first_publish_year'})
                return ok(source='Open Library', results=[{'title':r.get('title'),'authors':r.get('author_name',[]),'year':r.get('first_publish_year'),'url':'https://openlibrary.org'+r['key']} for r in d['docs']])
            if name == 'github_repos':
                d=public_json('https://api.github.com/search/repositories',{'q':q,'per_page':5,'sort':'stars'})
                return ok(source='GitHub', results=[{'name':r['full_name'],'url':r['html_url'],'description':r.get('description'),'stars':r['stargazers_count']} for r in d['items']])
            if name == 'pubmed':
                d=public_json('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi',{'db':'pubmed','term':q,'retmax':5,'retmode':'json'})
                return ok(source='PubMed', results=[{'pmid':i,'url':'https://pubmed.ncbi.nlm.nih.gov/'+i+'/'} for i in d['esearchresult']['idlist']])
            d=public_json('https://hn.algolia.com/api/v1/search',{'query':q,'tags':'story','hitsPerPage':5})
            return ok(source='Hacker News via Algolia',results=[{'title':r.get('title'),'url':'https://news.ycombinator.com/item?id='+str(r['objectID'])} for r in d['hits']])
        if name == 'holidays':
            country=args.get('country','').upper(); year=int(args.get('year',''))
            if not re.fullmatch(r'[A-Z]{2}',country) or not 1900 <= year <= 2100: return err('Invalid country or year')
            d=public_json(f'https://date.nager.at/api/v3/PublicHolidays/{year}/{country}',{})
            return ok(source='Nager.Date', results=[{'date':r['date'],'name':r['name']} for r in d[:60]])
        if name == 'currency':
            base=args.get('base','').upper(); target=args.get('target','').upper()
            if not all(re.fullmatch(r'[A-Z]{3}',i) for i in (base,target)) or base==target: return err('Use two different ISO currency codes')
            d=public_json('https://api.frankfurter.dev/v1/latest',{'base':base,'symbols':target})
            return ok(source='Frankfurter',date=d['date'],base=base,target=target,rate=d['rates'][target])
        if name in PRIVATE_SERVICES:
            env,url,params,fields=PRIVATE_SERVICES[name]
            d=private_json(env,url,params)
            return ok(source=name,results=fields(d))
        return err('Unknown or non-read-only tool')
    except (ValueError, TypeError, SyntaxError, ArithmeticError, ZoneInfoNotFoundError, OSError, KeyError, AttributeError):
        return err('Tool failed: invalid input, disabled network access or upstream unavailable')
