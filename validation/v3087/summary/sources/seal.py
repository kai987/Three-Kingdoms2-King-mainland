from pathlib import Path
import csv,hashlib,sys
p=Path(sys.argv[1]); index=p/'file-index.csv'; sums=p/'SHA256SUMS'
files=sorted(f for f in p.rglob('*') if f.is_file() and f not in (index,sums))
with index.open('w') as out:
    w=csv.writer(out,lineterminator='\n'); w.writerow(['path','bytes','sha256'])
    for f in files:w.writerow([f.relative_to(p).as_posix(),f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest()])
with sums.open('w') as out:
    for f in sorted(files+[index]):out.write(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+str(f.relative_to(p))+'\n')
