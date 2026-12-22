"""Rebuild the two scenario frames without resampling their embedded paper."""
from math import sqrt
from pathlib import Path
import re


def frame(asset, width, height, radius):
    file = Path('game/assets/controls') / (asset + '.svg')
    paper = re.search(r'<image [^>]+/>', file.read_text())[0]

    def path(inset):
        # Each corner shares a fixed centre at the edge of the SVG. The
        # radius grows by exactly the inset, including along the diagonal.
        r = radius + inset
        a = round(sqrt(r*r - inset*inset), 3)
        b, c = round(width-a, 3), round(height-a, 3)
        arc = f'A{r:g} {r:g} 0 0 0'
        return (f'M{a} {inset} H{b} {arc} {width-inset:g} {a} V{c} '
                f'{arc} {b} {height-inset:g} H{a} {arc} {inset} {c} '
                f'V{a} {arc} {a} {inset} Z')

    file.write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" preserveAspectRatio="none">
<defs>
  <clipPath id="shape"><path d="{path(2)}"/></clipPath>
  <linearGradient id="gold">
    <stop stop-color="#e5c17c"/><stop offset=".5" stop-color="#fff2cb"/><stop offset="1" stop-color="#e5c17c"/>
  </linearGradient>
  <linearGradient id="ink">
    <stop stop-color="#382612"/><stop offset=".5" stop-color="#ad7842"/><stop offset="1" stop-color="#382612"/>
  </linearGradient>
</defs>
{paper}
<g fill="none" stroke-linejoin="round">
  <path d="{path(2.5)}" stroke="#170f07" stroke-width="5"/>
  <path d="{path(2)}" stroke="url(#gold)" stroke-width="2"/>
  <path d="{path(4)}" stroke="url(#ink)" stroke-width="2"/>
  <path d="{path(5.4)}" stroke="url(#gold)" stroke-width=".8"/>
</g>
</svg>
''')


frame('start-selected', 340, 72, 9)
frame('difficulty', 199, 51, 6)
