"""Build or verify bounded, independently extractable V3052 bundles."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
from hashlib import sha256
from shutil import copyfileobj
import json

from v305_verify import check, safe_path, sha
from v3051_verify import save


def partition(raw):
    yield 'matrix-B1',[p for p in (raw/'matrix').glob('B1-*/*') if p.is_file()]
    yield 'matrix-B2',[p for p in (raw/'matrix').glob('B2-*/*') if p.is_file()]
    yield 'original-lifecycle',[p for p in (raw/'supplement').rglob('*') if p.is_file()]
    yield 'fixed-and-history',[p for name in ('fixed','history') for p in (raw/name).rglob('*') if p.is_file()]
    yield 'decision-and-escort',[p for name in ('exploratory','boundaries','legacy-305','custody-rust',
          'custody-python','custody-unobserved') for p in (raw/name).rglob('*') if p.is_file()]
    yield 'performance',[p for p in (raw/'performance').glob('*.json')]


def unpack(directory,manifest,extract=None):
    zipped=safe_path(directory,manifest['path'])
    check(zipped.stat().st_size==manifest['bytes'] and sha(zipped)==manifest['sha256'],zipped)
    with ZipFile(zipped) as archive:
        members=archive.infolist()
        check(len(members)==len(manifest['members']) and {m.filename for m in members}==set(manifest['members']),
              ('archive member set',zipped))
        for name,data in manifest['members'].items():
            check(archive.getinfo(name).file_size==data['bytes'],(zipped,name))
            checksum=sha256()
            with archive.open(name) as stream:
                if extract is None:
                    while chunk:=stream.read(1024**2):
                        checksum.update(chunk)
                    digest=checksum.hexdigest()
                else:
                    path=safe_path(extract,name)
                    path.parent.mkdir(parents=True,exist_ok=True)
                    check(not path.exists(),('duplicate unpacked member',path))
                    with path.open('wb') as output:
                        copyfileobj(stream,output,1024**2)
                    digest=sha(path)
            check(digest==data['sha256'],(zipped,name))
    return len(manifest['members'])


def build(raw,directory,section):
    bundles=directory/'bundles'
    bundles.mkdir(parents=True,exist_ok=True)
    for label,items in partition(raw):
        if section=='core' and label=='performance' or section=='performance' and label!='performance':
            continue
        check(items,(label,'no raw evidence'))
        path=bundles/f'v3052-{label}.zip'
        check(not path.exists(),path)
        listing={}
        with ZipFile(path,'w',compression=ZIP_DEFLATED,compresslevel=5) as archive:
            for item in sorted(items):
                check(item.is_file() and not item.is_symlink(),item)
                name=item.relative_to(raw).as_posix()
                check(name not in listing,name)
                archive.write(item,name)
                listing[name]=dict(bytes=item.stat().st_size,sha256=sha(item))
        check(path.stat().st_size<=100_000_000,('Split package by case before pushing',path))
        manifest=dict(path=path.relative_to(directory).as_posix(),bytes=path.stat().st_size,sha256=sha(path),members=listing)
        save(path.with_suffix('.manifest.json'),manifest)
        unpack(directory,manifest)


def verify(directory,extract):
    results={}
    for file in sorted((directory/'bundles').glob('v3052-*.manifest.json')):
        result=json.loads(file.read_bytes())
        results[result['path']]=dict(members=unpack(directory,result,extract),bytes=result['bytes'],
                                    sha256=result['sha256'],member_hashes_verified=True)
    check(len(results)==6,results)
    print(json.dumps(results,indent=2))


def historical(directory,extract):
    """Extract the already published V305/V3051 files needed by recomputation."""
    files=list((directory/'bundles').glob('*.manifest.json'))
    check(files,directory)
    for file in sorted(files):
        ref=json.loads(file.read_bytes())
        path=safe_path(directory,ref['path'])
        check(sha(path)==ref['sha256'],path)
        with ZipFile(path) as zipped:
            check(len(zipped.infolist())==len(ref['members']) and set(zipped.namelist())==set(ref['members']),path)
            for name,data in ref['members'].items():
                target=safe_path(extract,name)
                target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():
                    with zipped.open(name) as src,target.open('wb') as dst:
                        copyfileobj(src,dst,1024**2)
                check(target.stat().st_size==data['bytes'] and sha(target)==data['sha256'],target)


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=('build','verify','historical'))
    cli.add_argument('directory',type=Path)
    cli.add_argument('--raw',type=Path)
    cli.add_argument('--extract',type=Path)
    cli.add_argument('--section',choices=('core','performance','all'),default='all')
    args=cli.parse_args()
    if args.action=='build':
        build(args.raw,args.directory,args.section)
    elif args.action=='historical':
        historical(args.directory,args.extract)
    else:
        verify(args.directory,args.extract)


if __name__=='__main__':
    main()
