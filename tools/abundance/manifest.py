"""Cover the pilot data, instruments and the verified control manifest."""
from hashlib import sha256
from pathlib import Path
from subprocess import check_output

root=Path('docs/verification/abundance')
target=root/'SHA256SUMS'
files={Path('docs/verification/reserves/SHA256SUMS')}
for folder in (root,Path('tools/abundance')):
    files.update(p for p in folder.rglob('*') if p.is_file() and p!=target and
                 '__pycache__' not in p.parts and not p.name.startswith('.'))
control=check_output(['git','show','dc5eb626f7117bc9ad05e47fb2ff328a0595a5b3:docs/verification/reserves/SHA256SUMS'])
assert control==Path('docs/verification/reserves/SHA256SUMS').read_bytes()
target.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in sorted(files)))
print(len(files),'files')
