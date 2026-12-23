"""Measure archived outlines in font units, including the counters."""
import json
import sys
import kai

def sample(path):
    kai.load_source(path)
    result = {}
    for char in "開始遊戲督戰":
        pen = kai.Trace()
        kai.gs[kai.cmap[ord(char)]].draw(pen)
        shape = pen.shape()
        result[char] = round(2 * shape.area / shape.length, 2)
    return result

before = sample(sys.argv[1])
after = sample("game/assets/court-inscription.woff")
print(json.dumps(dict(before=before, after=after), ensure_ascii=False))
for group in ["開始遊戲", "督戰"]:
    widths = [after[c] for c in group]
    assert max(widths) < min(widths) * 1.2
