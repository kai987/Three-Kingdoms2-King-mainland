"""Prepare a separate comparison page from the preceding dated viewer."""
from pathlib import Path
from shutil import copyfile

root = Path('build/m550/rivers/report')
page = root/'map558'
page.mkdir(parents=True,exist_ok=True)
for f in (root/'map557').iterdir():
    if f.is_file() and f.suffix not in ('.html','.jpg'):
        copyfile(f,page/f.name)
for name in ['map-border-curves.js','map-survey-view.js','map-realms.js']:
    copyfile('game/'+name,page/name)
html = (root/'map557/index.html').read_text()
for a,b in [
    ('5.57','5.58'),('州胡海港与郡界','区界柔化对照'),
    ('<script src="map-survey-view.js">','<script src="map-border-curves.js"></script><script src="map-survey-view.js">'),
    ('const places={','const places={"永昌、兴古南界":[101.80769,21.1,111],'),
    ("const names=['zhouhu'", "const names=['border','zhouhu'"),
    ('<label><input type="checkbox" id="old">原区界',
     '<label><input type="checkbox" id="smooth" checked>柔化边界</label>'
     '<label><input type="checkbox" id="old">5.54 旧界'),
    ('districts(GameMapSurvey,date,ids)',"districts(GameMapSurvey,date,ids,$('#smooth').checked?GameBorderCurves:null)"),
    ('dates.onchange=selectDate;', "dates.onchange=$('#smooth').onchange=selectDate;"),
    ('山川推定界 · 选日期切换城址与开局势力','取消柔化可查看同期开局的原始折线')]:
    assert a in html,a
    html = html.replace(a,b)
(page/'index.html').write_text(html)
print('GIS viewer',page)
for name in ('before.jpg','after.jpg'):
    picture = Path('build/m558')/name
    if not picture.exists():
        picture = Path('docs/verification/map-558')/name
    if picture.exists():
        copyfile(picture,page/name)
copyfile('tools/map-558/compare.html',page/'compare.html')
