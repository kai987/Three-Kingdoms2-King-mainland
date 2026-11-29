"""Verify bounded V3053 archives, and preserve relative raw member paths on extraction."""
from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from v3051_verify import save
from v3052_packages import unpack
from v305_verify import check, read_json, sha

LABELS = ('matrix-B1','matrix-B2','fixed-history-escorts','diagnostic','performance')


def include(raw, label):
    if label.startswith('matrix-'):
        group=label.split('-')[1]
        return (raw/'matrix').glob(group+'-*/*')
    groups={
        'fixed-history-escorts':('fixed','history','escorts'),
        'diagnostic':('trials','trials-failed-01','supplement'),
        'performance':('performance',),
    }
    return (p for name in groups[label] for p in (raw/name).rglob('*'))


def build(raw, archive, labels):
    for label in labels:
        paths=[p for p in sorted(include(raw,label)) if p.is_file()]
        check(paths,('No raw evidence',label))
        zip_path=archive/'bundles'/f'v3053-{label}.zip'
        check(not zip_path.exists(),zip_path)
        index={}
        with ZipFile(zip_path,'w',compression=ZIP_DEFLATED,compresslevel=3) as bundle:
            for path in paths:
                name=path.relative_to(raw).as_posix()
                check(name not in index and not path.is_symlink(),name)
                bundle.write(path,name)
                index[name]=dict(bytes=path.stat().st_size,sha256=sha(path))
        check(zip_path.stat().st_size<100_000_000,zip_path)
        data=dict(path=zip_path.relative_to(archive).as_posix(),bytes=zip_path.stat().st_size,
                  sha256=sha(zip_path),members=index)
        save(zip_path.with_suffix('.manifest.json'),data)
        unpack(archive,data)


def verify(archive, extract, labels):
    verified={}
    for label in labels:
        new=read_json(archive/'bundles'/f'v3053-{label}.manifest.json')
        verified[label]=dict(path=new['path'],bytes=new['bytes'],sha256=new['sha256'],
                             members=unpack(archive,new,extract))
    return verified


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=('build','verify'))
    cli.add_argument('archive',type=Path)
    cli.add_argument('--raw',type=Path)
    cli.add_argument('--extract',type=Path)
    cli.add_argument('--label',choices=LABELS,action='append')
    cli.add_argument('--report',type=Path)
    args=cli.parse_args()
    labels=args.label or LABELS
    if args.action=='build':
        build(args.raw,args.archive,labels)
    else:
        result=verify(args.archive,args.extract,labels)
        if args.report:
            save(args.report,result)
        else:
            print(result)


if __name__=='__main__':
    main()
