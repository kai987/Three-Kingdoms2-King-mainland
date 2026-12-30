"""Local, replayable browser fixture. No user saves or external services."""
from pathlib import Path
import json
from test_remake_operations import start
from remake import industry

session = start()
town = industry.pool(session.game.state)['towns']['fuling']
industry.change(town,'barge',1)
session.command('strategy',dict(action='industry',city='fuling',op='ship',task='commission',
                               hull='barge',actor=9),session.revision)
data = session.export_save(compact=True)
session.load_save(data,session.revision)
assert data == session.export_save(compact=True)
target = Path('build/navy24/ship.json')
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
print(target.stat().st_size)
