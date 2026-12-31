"""Read the shipped cmaps, check actual outlines and compare the two display stacks."""
from pathlib import Path
import csv
import json
from fontTools.ttLib import TTFont

root = Path('build/kin50')
corpus = json.loads((root/'chars.json').read_text())
roster = set(corpus['zh-Hant']['names'])
jp = set(corpus['ja']['names'])
source = set(corpus['source'])
print('Locale samples:', [(key, {k:len(s) for k,s in corpus[key].items()}) for key in ('zh-Hant','ja')])
print('Source symbols:',len(source))


def shape(ft,name):
    glyph = ft['glyf'][name]
    pts,ends,_ = glyph.getCoordinates(ft['glyf'])
    return list(pts),list(ends),ft['hmtx'][name]


def inspect(font, verify):
    old = TTFont(root/'original'/font.name)
    shipped = Path('game/assets')/font.name
    ft = TTFont(shipped) if verify and shipped.read_bytes()!=font.read_bytes() else old
    cmap = ft.getBestCmap()
    if ft is not old:
        changed = []
        for cp,name in old.getBestCmap().items():
            if cp not in cmap or shape(ft,cmap[cp]) != shape(old,name):
                changed.append(cp)
        print(font.stem, len(cmap), 'mismatched original outlines/metrics', len(changed),changed[:12])
        assert not changed
    out = set()
    for c in source:
        name = cmap.get(ord(c))
        if not name or name == '.notdef':
            continue
        if 'glyf' in ft and not ft['glyf'][name].numberOfContours:
            continue
        out.add(c)
    return out


def audit(final):
    glyphs={f.stem:inspect(f,final) for f in sorted((root/'original').glob('*woff*'))}
    assert len(glyphs)==9
    zh = glyphs['court-inscription']|glyphs['court-inscription-text']
    primary = glyphs['court-brush-jp']
    ja = zh | {c for c in primary if 0x3000<=ord(c)<=0x9fff or 0xff01<=ord(c)<=0xff60}
    prose_ja = glyphs['notoserifjp-500'] | (zh if final else set())
    prose_zh = zh | {c for c in glyphs['court-reading'] if 0x3000<=ord(c)<=0x9fff
                     or 0xff01<=ord(c)<=0xff60 or 0x20000<=ord(c)<=0x2ffff}
    glyphs.update(ui_zh=zh,ui_ja=ja,prose_zh=prose_zh,prose_ja=prose_ja,
                  subtitle_ja=glyphs['shipporimincho-600']|prose_ja)
    for role in ('court-kai','court-miu'):
        glyphs[role+'_zh'] = glyphs[role] | zh
        glyphs[role+'_ja'] = glyphs[role] | ja
    if final:
        assert all(source <= glyphs[k] for k in glyphs if k.endswith(('_zh','_ja')))
    return glyphs


before,after = audit(False),audit(True)
with (root/'fonts.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['font','phase','zh_names_missing','ja_names_missing','source_missing','zh_name_gaps','ja_name_gaps'])
    for key in before:
        for phase,fonts in [('before',before),('after',after)]:
            missing = [s-fonts[key] for s in (roster,jp,source)]
            w.writerow([key,phase,*(len(m) for m in missing),*(''.join(sorted(m)) for m in missing[:2])])
with (root/'gaps.json').open('w') as f:
    json.dump({k:{name:''.join(sorted(source-fonts[k])) for name,fonts in [('before',before),('after',after)]}
               for k in before},f,ensure_ascii=False,indent=1)
    f.write('\n')
