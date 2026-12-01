"""Build a relocatable, sorted index for an archive after all receipts are present."""
import csv
from hashlib import sha256
from pathlib import Path


def inventory(root):
    paths=sorted(p for p in root.rglob('*') if p.is_file() and p.relative_to(root).as_posix() not in ('file-index.csv','SHA256SUMS'))
    assert all(not p.is_symlink() for p in paths)
    def row(p):
        return [p.relative_to(root).as_posix(),p.stat().st_size,sha256(p.read_bytes()).hexdigest()]
    rows=[row(p) for p in paths]
    index=root/'file-index.csv'
    with index.open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['path','bytes','sha256'])
        writer.writerows(rows)
    rows.append(row(index))
    (root/'SHA256SUMS').write_text(''.join(f'{digest}  {name}\n' for name,size,digest in sorted(rows)))
if __name__=='__main__':
    inventory(Path(__file__).resolve().parents[2])
