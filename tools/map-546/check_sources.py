"""Optional online recheck. No network requests are made by tests or the game."""
import collections
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import time

refs = Path('game/config/references')
cache = Path('build/m546')
cache.mkdir(parents=True, exist_ok=True)


def page(url, name):
    path = cache / (name + '.html')
    if not path.exists():
        time.sleep(1)
        content = subprocess.check_output(['curl', '-fsSL', '--max-time', '25', url])
        path.write_bytes(content)
    raw = path.read_bytes()
    print(hashlib.sha256(raw).hexdigest(), url, flush=True)
    return raw.decode('utf-8')


roster = json.loads((refs / 'san14-roster.json').read_text())['officers']
jp = page('https://www.gamecity.ne.jp/sangokushi14/officers-list.html', 'jp')
names = re.findall(r'<div>(\d+)<b>([^<]+)</b>', jp)
assert names == [(str(p['official_list_number']), p['name_japanese']) for p in roster]
print('Official list numbers and Japanese names verified', len(names))
abilities = json.loads((refs / 'san14-abilities.json').read_text())
assert [p['person_id'] for p in roster] == [p['person_id'] for p in abilities['abilities']]
fields = ('leadership', 'martial_strength', 'intellect', 'politics', 'charisma')
total = 0
for source in abilities['source_manifests']:
    url = source['url']
    data = page(url, url.split('-')[-2])
    # Count repeated names separately, even when multiple tables restart at row 2.
    observed = collections.Counter()
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>', data, re.S):
        cells = [html.unescape(re.sub('<[^>]+>', '', td)).strip() for td in
                 re.findall(r'<t[hd]\b[^>]*>(.*?)</t[hd]>', tr, re.S)]
        if len(cells) >= 6 and all(v.isdigit() for v in cells[1:6]):
            observed[cells[0], tuple(map(int, cells[1:6]))] += 1
    expected = collections.Counter((p['source_name'], tuple(p['stats'][k] for k in fields))
                                   for p in abilities['abilities'] if p['source_url'] == url)
    print('matched', sum((observed & expected).values()), 'of', source['numeric_rows'])
    if observed != expected:
        print('unmatched', expected - observed, 'new', observed - expected)
    total += sum((observed & expected).values())
assert total == 1000, total
print('Matched names and all five values', total)
