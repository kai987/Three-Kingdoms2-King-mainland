from pathlib import Path
import csv,hashlib,json,subprocess,platform,sys
from collections import Counter
import gzip
root=Path.cwd(); archive=Path(sys.argv[1]); checks=archive/'summary/checks'
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
proto=json.loads((root/'docs/natural-wharf-v3081/protocol.json').read_text())
base=proto['baseline']; toolsha=git('rev-parse','HEAD'); tree={}
for folder in ['source','game','crates/march-core']:
    assert git('rev-parse',toolsha+':'+folder)==git('rev-parse',base+':'+folder)
    tree[folder]=git('rev-parse',base+':'+folder)
files=[root/'game/config'/name for name in ['route-geometry.json','map-source.json','route-corridors.json','navigation-geometry.json','river-network.json']]+[root/'game/assets/city-positions.json',root/'build/march-core/libmarch_core.dylib']+[root/'game/data/campaigns'/str(sc+'.json') for sc in proto['scenarios']]
rows=[]; sums=Counter()
for stage in ('discovery','holdout'):
    for p in sorted((archive/'raw'/stage).glob('*/*/run.json')):
        m=json.loads(p.read_text()); au=m['audit']; assert au['audited_commands']==m['turns'] and not au['city_resource_mismatches']
        sums.update({k:au[k] for k in ('audited_commands','city_resource_accounts_checked','city_resource_mismatches','city_postings')})
        rows.append({k:m[k] for k in ('scenario','seed','version','turns','opening_checksum','initial_world','catalog_sha256','terminal_phase','backend')} | {'raw':str(p.parent.relative_to(archive)),'stage':stage,'opening_sha256':sha(p.parent.parent/'opening.json.gz')})
assert len(rows)==30
manifest={'engine_git':base,'source_git':toolsha,'protocol_commit':git('rev-parse','d0453132'),'git_trees':tree,'machine':platform.machine(),'system':platform.system(),'python':sys.version.split()[0],'hash_seed':0,'engine_binary_and_inputs_sha256':{str(p.relative_to(root)):sha(p) for p in files},'rules':json.loads((root/proto['opening']).read_text()),'varying_option':'transport_infrastructure_rules_version','personnel_reservation_3075':False,'account_checks_both_arms':dict(sums),'runs':rows}
(checks/'simulation-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
