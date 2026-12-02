from pathlib import Path
import hashlib,json,sys,subprocess,platform
root=Path(sys.argv[1]); rules=Path('docs/grain-timing-v3083/protocol.json')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
checks=root/'summary/checks'
c=json.loads(rules.read_text());c.update(source=git('rev-parse','HEAD'),protocol_commit=git('log','--format=%H','--diff-filter=A','--',str(rules)).splitlines()[-1],prior_archives=['9dfdff44875a16c8bb61249a89957a891ff15312','e441c579'],backend='rust',python=platform.python_version(),machine=platform.machine(),hash_seed=0)
c['input_sha256']={str(p):sha(p) for p in [rules,Path('docs/personnel-competition-v3075/opening.json'),Path('build/march-core/libmarch_core.dylib'),Path('game/config/map-source.json'),Path('game/config/route-geometry.json'),*[Path('game/data/campaigns')/(sc+'.json') for sc in c['scenarios']]]}
c['observed_commands']=0;c['checked_accounts']=0;c['account_mismatches']=0
for p in (root/'raw/holdout').glob('*/*/run.json'):
    a=json.loads(p.read_text())['audit']
    c['observed_commands']+=a['audited_commands'];c['account_mismatches']+=a['city_resource_mismatches'];c['checked_accounts']+=a['city_resource_accounts_checked']
assert c['observed_commands']==2160 and c['account_mismatches']==0
(checks/'manifest.json').write_text(json.dumps(c,indent=2)+'\n')
