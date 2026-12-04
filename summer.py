import json
from pathlib import Path
from remake.session import CampaignSession
raw=json.loads(Path('build/study/inputs/720.json').read_bytes())
session=CampaignSession([Path('game/data/campaigns')/(raw['scenario'].removeprefix('mainland')+'.json')],record_journal=False)
session.load_save(raw,0)
for i in range(15):session.command('observe_turn',{},session.revision)
s=session.export_save()
assert s['state']['turn']==736 and s['state']['month']==7
Path('build/study/735.json').write_text(json.dumps(s,ensure_ascii=False,separators=(',',':')))
