"""Run inside the Compose core container. Reads only the public example page."""
import json
import time
import urllib.request


def browse(url):
    request = urllib.request.Request(
        'http://127.0.0.1:8080/v1/command',
        data=json.dumps({'message': '/browse ' + url}).encode(),
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


for attempt in range(10):
    try:
        blocked = browse('https://denied.invalid/')
        if not blocked['ok'] and 'OBSCURA_ALLOWED_HOSTS' in blocked['message']:
            break
    except OSError:
        pass
    time.sleep(1)
else:
    raise SystemExit('Expected a host rejection from the Obscura reader. Check both containers.')

result = browse('https://example.com/')
if not result['ok']:
    raise SystemExit(result['message'])
page = result['data']
if (page['source'] != 'Obscura' or page['url'] != 'https://example.com/' or
        'Example Domain' not in page['title'] or not page['text'].strip()):
    raise SystemExit('Unexpected snapshot from example.com')
print('Passed: ALEX rejected an unapproved host and read Example Domain using Obscura.')
