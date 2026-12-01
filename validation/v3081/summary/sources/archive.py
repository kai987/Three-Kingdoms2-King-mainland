from pathlib import Path
import shutil,gzip,hashlib,json,sys
from v3081_analysis import variant_bytes
root, target = map(Path,sys.argv[1:])

def hashed(stream, adaptation=None):
    h=hashlib.sha256(); length=0
    with gzip.open(stream,'rb') as file:
        for line in file:
            data=adaptation(line) if adaptation else line
            length+=len(data); h.update(data)
    return h.hexdigest(),length

for stage in ('discovery','holdout'):
    for case in sorted((root/stage).iterdir()):
        dest=target/stage/case.name
        dest.mkdir(parents=True,exist_ok=True)
        shutil.copy2(case/'opening.json.gz',dest)
        shutil.copytree(case/'3043',dest/'3043',dirs_exist_ok=True)
        arm=dest/'308'; arm.mkdir(exist_ok=True)
        for name in ('run.json','terminal.json.gz'):
            shutil.copy2(case/'308'/name,arm)
        ctl=case/'3043/events.jsonl.gz'; exp=case/'308/events.jsonl.gz'
        actual=hashed(exp)
        if actual==hashed(ctl,variant_bytes):
            meta={'base':'../3043/events.jsonl.gz','transformation':'v3081_analysis.variant_bytes','uncompressed_sha256':actual[0],'uncompressed_bytes':actual[1],'original_gzip_sha256':hashlib.sha256(exp.read_bytes()).hexdigest()}
            (arm/'events.ref.json').write_text(json.dumps(meta,indent=2)+'\n')
        else:
            shutil.copy2(exp,arm)
