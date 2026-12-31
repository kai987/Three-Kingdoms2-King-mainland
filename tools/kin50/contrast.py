"""Measure text colours against the actual paper texture underneath their ink."""
import json
import re
import sys

from PIL import Image


def luminance(rgb):
    def linear(c):
        x = c/255
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    return sum(linear(c)*weight for c,weight in zip(rgb,(.2126,.7152,.0722)))


ink = luminance(map(int,re.findall(r'\d+',sys.argv[1])))
bg = Image.open(sys.stdin.buffer).convert('RGB')
ratios = [(luminance(pixel)+.05)/(ink+.05) for pixel in bg.getdata()]
print(json.dumps(dict(pixels=len(ratios), minimum=round(min(ratios),2),
                      average=round(sum(ratios)/len(ratios),2))))
