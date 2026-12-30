"""Lay out a new painting pass for unmatched slots, preserving identity order."""
import sys
from collect import collect,base,pages,b,d,save,read,subprocess
candidates,best,unmatched=collect()
retakes=read(d/'retakes.json') if (d/'retakes.json').exists() else {}
pending={i for k,r in retakes.items() if not (b/'scores'/(k+'.json')).exists() for i in r['ids']}
if '--margin' in sys.argv:
    unmatched=[uid for uid,t in best.items() if (t['gap']/t['side']<.043 or uid in (1169, 1203, 1219, 1172, 1239, 1253, 518, 516, 120, 1194, 1183, 1224, 1208)) and len([x for x in candidates.values() if x['id']==uid and 'reason' not in x])<3]
gridOf={i:v['grid'] for v in read(d/'first.json').values() for i in v['ids']}
def group(i):
    r=base[str(i)]
    # Return marginal turns and front-facing raised chins to a modest lateral angle.
    if i in best:return 'preserve'
    if any(t['id']==i and t.get('reason')=='edge' for t in candidates.values()):return 'preserve'
    if abs(r['yaw'])<10:return 'turn'
    if abs(r['yaw'])>20:return 'straighten'
    return 'level'
def build(letter,grid,ids,pose):
    if not ids:return
    count=len([k for k in retakes if k[0]==letter])+1
    k=f'{letter}{count:03}'
    retakes[k]=dict(grid=grid,ids=ids)
    if pose=='preserve':
        retakes[k]['source']=[best[i]['source'] if i in best else max((key for key,t in candidates.items() if t['id']==i and t.get('reason')=='edge'),key=lambda k:candidates[k]['match']) for i in ids]
    n=grid*grid
    cmd={'preserve':'OUTPAINT each square. Keep EXACTLY the current head poses and all angles. Do not zoom in. Keep the heads small and lower them to the center in each cell.', 'turn':"""CRUCIAL DIFFERENCE FROM INPUT: repaint the pose of EVERY face, turn all their heads slightly TO THE VIEWER'S LEFT (about 16 degrees) in a SHALLOW three-quarter view. The nose points a little toward the LEFT EDGE of the picture. BOTH eyes and BOTH cheeks visible, NO profiles. Chin LEVEL, or a hair lower. No head-on views. Change the head direction, not just their gaze.""",
    'level':"""Show both eyes and both cheeks clearly. Keep the original left or right direction exactly. Eye-level horizontal view. Raise any deeply dipped chins to level, lower upward chins to level. No low angle, no tilted head.""",
    'straighten':"""IMPORTANT CHANGE to input: turn EVERY face substantially toward the viewer, both eyes equally clear. A near frontal portrait looking straight at the viewer, chin tucked in, gaze steady, both ears visible around the temples. Eliminate strong sideways poses. No profile. Change head direction, not just gaze."""}[pose]
    if letter in 'lnprtvxz':cmd=cmd.replace('LEFT','RIGHT').replace('16 degrees','14 degrees')
    p=f"""REDRAW a square {grid}x{grid} officer portrait grid of the exact characters supplied in the reference, matched precisely position by position. {cmd}
High fidelity Three Kingdoms portrait paintings. Crisp rich historical realism, sharply resolved detailed brushwork, same facial features, strength and personality as the source. Match age, eyes, beard length and colour, same hair, headgear, clothing, armour, embroidery, and weapon details. Complete the missing top of every cap, plume, hairpin and bun. Ensure a distinct period landscape or city scene behind each, using THEIR ORIGINAL BACKGROUNDS. Replace all green-grey masking with painted scene. Square canvas, {grid} columns and {grid} rows of EQUALLY sized SQUARE paintings, no gaps or dividers, each image extends to the edges of its cell. No margins, labels or text. 1254 x 1254.
Upper chest and two shoulders, chins just below center, eyes halfway down square. Make the headdresses smaller. Complete all the missing clipped parts. ESSENTIAL: first paint a full continuous horizontal strip 40 pixels tall with ONLY THE SCENERY at the top of every cell above all plumes, buns, helmets. Allow a generous 14 percent strip of scenery ABOVE each highest helmet, topknot, hat or feather, including all rows. NO CUTOFF. Scale the entire bust down slightly if necessary. No hands. {cmd}"""
    p+='\nMANDATORY: pull camera back for chest-up, never crop the top. A full strip of SKY above each completely visible headdress takes precedence. Reconstruct ALL missing parts of hats, not capped by the edges of the frame.'
    if pose=='preserve':p=f'''Repaint and OUTPAINT this historical strategy portrait atlas. Output a single SQUARE 1254 x 1254 image, EXACTLY {grid} columns x {grid} rows, {n} PERFECT EQUAL SQUARE PAINTINGS touching edge-to-edge without gutters. The grey-green areas of the guide are THE MISSING PARTS TO PAINT. Extend each cell out to its edges completely. No grey areas, no margins, no lines, no frames, no text. The portraits must remain in the exact same order. Individually repaint every cell, fine sharply detailed realistic period oil painting. Preserve individual likeness faithfully. Same facial expression, clothing, headpiece, hairstyle, armour, age and distinct scenic background behind each. Preserve the direction of each face precisely.
CRITICAL: All heads with ENTIRE hats, hair buns, helmet tips and ornaments must be FULLY INSIDE each square, with a CLEAR HORIZONTAL STRIP at least 12 percent of the tile height of fully painted scenery ABOVE the highest tip of the headdress. Restore cut-off tops completely. All the figures LOWER in each frame, eyes just below mid height, show both shoulders and upper chest. NO ZOOMING IN. Nothing touching the top. At the top of each tile leave at least 40 pixels of uninterrupted background.'''
    if n>len(ids):p+=f' Leave the last {n-len(ids)} positions blank.'
    (d/'prompts'/f'{k}.txt').write_text(p+'\n')
    todo.append(k)
todo=[]
if __name__=='__main__':
    (d/'prompts').mkdir(exist_ok=True)
    letter=sys.argv[1]
    for g in [4,3,2]:
        for pose in ['preserve','turn','level','straighten']:
            chosen=[i for i in unmatched if i not in pending and gridOf[i]==g and group(i)==pose]
            for j in range(0,len(chosen),g*g):
                ids=chosen[j:j+g*g]
                if len(ids)==g*g:build(letter,g,ids,pose)
                elif '--tail' in sys.argv:
                    # Use spare positions for alternate takes of the same person.
                    build(letter,g,(ids*(g*g))[:g*g],pose)
    save(d/'retakes.json',retakes)
    print(len(todo),todo,flush=True)
    if todo:subprocess.run(['node','tools/art37/guide.cjs',*todo],check=True)
