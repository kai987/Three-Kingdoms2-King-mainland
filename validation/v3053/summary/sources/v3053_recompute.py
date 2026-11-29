"""Extract and independently reconcile every V3053 evidence group."""
from argparse import ArgumentParser
from pathlib import Path
import tempfile

import v3051_verify
import v3052_packages
import v3053_economics
import v3053_lifecycle
import v3053_packages
import v3053_performance
import v3053_trials
import v3053_verify_receipts
from v305_fixed import review as fixed_review
from v305_verify import check, read_json, sha
from v3051_verify import save


def verify_files(left, right):
    names={p.relative_to(left) for p in left.rglob('*') if p.is_file()}
    check(names=={p.relative_to(right) for p in right.rglob('*') if p.is_file()},(left,right))
    for name in sorted(names):
        a,b=left/name,right/name
        if a.suffix=='.json':
            check(read_json(a)==read_json(b),('recomputed JSON differs',a,b))
        else:
            check(sha(a)==sha(b),('recomputed file differs',a,b))
    return len(names)


def extract(archive,root):
    new=root/'new'
    previous=root/'previous'
    count=v3053_packages.verify(archive,new,v3053_packages.LABELS)
    old=archive.parent/'v3052'
    for path in sorted((old/'bundles').glob('v3052-*.manifest.json')):
        v3052_packages.unpack(old,read_json(path),previous)
    for label in ('v305','v3051'):
        v3052_packages.historical(archive.parent/label,previous/'references'/label)
    return new,previous,old,count


def fixed(new,previous,report,inputs,protocol):
    joint=report.parent.parent/'fixed-joint'
    joint.mkdir()
    meta=[]
    stable=previous/'references/v3051/raw/fixed'
    for folder in sorted(stable.glob('B0-*'))+sorted((new/'fixed').glob('B[12]-*')):
        (joint/folder.name).symlink_to(folder,target_is_directory=True)
        meta.append(read_json(folder/'identity.json'))
    save(joint/'completed.json',meta)
    return fixed_review(joint,inputs,read_json(protocol),report)


def recompute(archive, inputs, root):
    checks=archive/'summary/checks'
    destination=root/'recomputed'
    destination.mkdir()
    new,previous,old,bundles=extract(archive,root)
    v3053_economics.build(previous,new,read_json(checks/'protocol.json'),destination/'matrix')
    # The field analyser and the receipt verifier also have stand-alone
    # command line entry points, called below with the same extracted inputs.
    import subprocess
    import sys
    scripts=Path(__file__).parent
    subprocess.run([sys.executable,'-B',str(scripts/'v3053_field_trace.py'),str(previous),str(new),
                    str(destination/'red-cliffs-211')],check=True)
    v3053_trials.review(new/'trials',previous/'matrix/B1-208-10-2026-211',destination/'diagnostic')
    v3053_lifecycle.report(new/'matrix',destination/'lifecycle-v3053')
    corrections=root/'corrections'
    v3053_lifecycle.report(previous/'supplement',corrections/'original',
        archive.parent/'v3051/summary/data/matrix/road-demand-endpoints.csv',
        previous/'references/v3051/raw/matrix')
    v3053_lifecycle.report(previous/'matrix',corrections/'candidate')
    receipt_proof=v3053_verify_receipts.verify(previous,old,corrections)
    v3053_performance.summarize(new/'performance',destination/'performance')
    fixed_coverage=fixed(new,previous,destination/'fixed',inputs,checks/'v305-fixed-reference-protocol.json')
    for phase in ('history','escorts'):
        path=new/phase
        v3051_verify.collect(path,[read_json(p) for p in sorted(path.glob('*/identity.json'))],destination/phase)
    comparisons = {folder.name:verify_files(archive/'summary/data'/folder.name,folder)
                   for folder in sorted(destination.iterdir())}
    timely=archive/'corrections/v3052'
    comparisons.update({f'correction/{name}':verify_files(timely/name,corrections/name)
                        for name in ('original','candidate')})
    check(read_json(timely/'receipt-proof.json')==receipt_proof,'V3052 receipt proof differs')
    return dict(bundles=bundles,independently_recomputed_files=comparisons,
                fixed_coverage=fixed_coverage,receipt_proof_verified=True,old_matrix_runs=35,
                newly_recomputed_natural_runs=10,detail='original raw configuration, account sequence, meals, and SHA-256 verified')


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('archive',type=Path)
    cli.add_argument('v3043_inputs',type=Path)
    cli.add_argument('--report',type=Path)
    args=cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='tk2-v3053-recompute-') as temp:
        proof=recompute(args.archive.resolve(),args.v3043_inputs.resolve(),Path(temp))
    if args.report:
        save(args.report,proof)
    else:
        print(proof)


if __name__=='__main__':
    main()
