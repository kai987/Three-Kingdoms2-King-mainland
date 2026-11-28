"""Re-open the published bundle bytes and recompute the delivered tables."""
from argparse import ArgumentParser
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from v305_verify import check, read_json, sha
from v3051_verify import collect, compare, csv_file
from reconcile import command_scope, numbers, receipt_posts


def extract(archive, output, pattern):
    file_count=0
    for m in sorted((archive/'bundles').glob(pattern)):
        manifest=read_json(m)
        package=archive/manifest['path']
        check(sha(package)==manifest['sha256'] and package.stat().st_size==manifest['bytes'],package)
        with ZipFile(package) as zipped:
            check(zipped.testzip() is None and set(zipped.namelist())==set(manifest['members']),package)
            for name,identity in manifest['members'].items():
                path=(output/name).resolve()
                check(path.is_relative_to(output.resolve()),name)
                raw=zipped.read(name)
                check(len(raw)==identity['bytes'] and hashlib.sha256(raw).hexdigest()==identity['sha256'],name)
                path.parent.mkdir(parents=True,exist_ok=True)
                if path.exists():
                    check(sha(path)==identity['sha256'],name)
                else:
                    path.write_bytes(raw)
                file_count+=1
    return file_count


def same(raw,shipped,name):
    check((raw/name).read_bytes()==(shipped/name).read_bytes(),name)


def verify(archive,reference):
    with TemporaryDirectory(prefix='tk2-v3051-independent-') as tmp:
        temp=Path(tmp)
        extracted=temp/'candidate'
        old=temp/'previous'
        members=extract(archive,extracted,'*.manifest.json')
        old_members=extract(reference,old,'v305-matrix-*.manifest.json')
        src=extracted/'raw'
        shipped=archive/'summary/data'
        out=temp/'recomputed'
        out.mkdir()
        phases={'matrix':10,'entry':6,'new-tail-rust':2,'new-tail-python':2,'old-tail-exact':2,
                'old-tail-compat':2,'history':9,'preflight':3}
        for phase,count in phases.items():
            metadata=read_json(src/phase/'completed.json')
            check(len(metadata)==count,(phase,count))
            scored=collect(src/phase,metadata,out/phase)
            if phase=='matrix':
                current=scored
            for name in ('scenario-scores.csv','road-demand-endpoints.csv','road-duty-endpoints.csv',
                         'same-state-branches.json','escort-reuse.json','safety-actions.json'):
                same(out/phase,shipped/phase,name)
        old_raw=old/'raw/matrix'
        previous=collect(old_raw,read_json(old_raw/'completed.json'),out/'matrix/reference')
        same(out/'matrix/reference',shipped/'matrix/reference','scenario-scores.csv')
        pairs,alerts=compare([*[r for r in previous if r['group']=='B0'],*current],
                             read_json(archive/'summary/checks/v305-protocol.json'))
        csv_file(out/'matrix/pairwise.csv',pairs)
        csv_file(out/'matrix/balance-alerts.csv',alerts,headers=('scenario','seed','strategy','baseline','candidate'))
        for filename in ('pairwise.csv','balance-alerts.csv'):
            same(out/'matrix',shipped/'matrix',filename)
        receipt_posts(src,out/'escort-reuse-postings.csv')
        command_scope(old,src)
        same(out,shipped,'escort-reuse-postings.csv')
        numbers(out/'matrix',out)
        for path in ('targeted-recovery.csv','aggregates.json'):
            same(out,shipped,path)
        return {'member_checks':members,'reference_member_checks':old_members,'raw_recomputations':phases,
                'recomputed_reference_runs':len(previous),'matrix_data_byte_exact':True}


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('reference',type=Path)
    args=parser.parse_args()
    from json import dumps
    print(dumps(verify(args.archive,args.reference),ensure_ascii=False,indent=2))
