"""Refresh the static scene allowlist and bilingual History 2.0 event entries."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake.works_catalog import EVENTS, PLANS, SOURCES
from remake.public_works import budget, effect_details
from remake.youzhou import CHAPTERS as YOUZHOU
from remake.history_arc import STORIES, SURRENDER, DEATH, RAIDS, SPIRIT, EXPEDITIONS, FRIENDLY


def entry(s):
    if s.key=='pallava':
        return dict(counts=[1,0,1],front=False,title=s.title,text=s.context,alternative=s.alternative,
                    effect=('收錄南方見聞，城池歸屬不變','南方の報せを記録する。都市の所属は変わらない'),
                    sources=[['Pallavas','https://doi.org/10.1002/9781119399919.eahaa00499']])
    book = {'S':'三國志','H':'後漢書','J':'晉書'}[s.source[0]]
    chapter = book+'/卷'+s.source[1:].zfill(2)
    sides = list(dict.fromkeys(owner for _,owner in s.seats))
    action = {
        'zhuo':('聚眾扶漢','義勇兵を募る'),
        'zoujing':('應校尉之召','校尉の招きに応じる'),
        'guangyang':('州郡長官遇害','刺史と太守を失う'),
        'zhoumu':('採納州牧之議','州牧の設置を認める'),
        'southrevolt':('羌渠身亡，於夫羅統領在外部眾','羌渠が死亡し、於夫羅が出征部隊を率いる'),
        'southescort':('騎兵護送天子','騎兵が天子を護衛'),
        'xiyu':('遣使撫勞西域三國 · 城池歸屬不變','西域三国に返使を送る · 都市の所属は変わらない'),
        'ganlu':('曹髦遇弒，司馬昭暫掌魏政 · 六月若條件允許則迎立曹奐',
                 '曹髦が弑され、司馬昭が一時国政を担う · 六月に条件が整えば曹奐を擁立'),
        'longzhong':('採納隆中對 · 孫權仍主政時，對吳外交 +10（至上限）',
                     '隆中対を採用 · 孫権が君主なら対呉感情 +10（上限まで）'),
        'fleet':('優先進軍吳境，勝負由實戰決定','呉への進撃を優先、勝敗は戦闘次第'),
        'jiahq':('維持各路進軍優先','諸軍の進撃を引き続き優先'),
        'floodfan':('襄陽軍糧損失 30%，蜀軍優先攻襄陽','襄陽の兵糧を30%失い蜀軍は襄陽を優先'),
        'xuyou':('許攸轉投曹操','許攸が曹操に仕える'),
        'sunce':('孫策身亡，孫權繼位','孫策が死去し孫権が継ぐ'),
        'baidi':('劉備病逝，劉禪繼位','劉備が死去し劉禅が継ぐ'),
        'lubu':('董卓身亡，王允主持朝政','董卓が死去し王允が朝政を執る'),
        'changan':('王允身亡，李傕掌權','王允が死去し李傕が実権を握る'),
        'jin':('司馬炎執掌朝廷，改旗為晉','司馬炎が即位し晋の旗に替わる'),
        'steppe':('分調三分之一預備兵至東部','予備兵の三分の一を東部に移す'),
        'kebineng':('部眾離散，軍心受挫','諸部が離散し士気が下がる'),
    }
    key=s.key
    if key in SURRENDER:
        effect=('全勢力歸降，交出所有城池與軍隊，本方戰役結束','全都市と軍勢を引き渡して降伏し、自勢力の戦役を終了')
    elif key in action:
        effect=action[key]
    elif key in DEATH:
        who={607:'張角',132:'何進',765:'馬謖',440:'諸葛亮',189:'魏延',147:'關羽',406:'鍾會'}[DEATH[key]]
        effect=(who+'身亡，所部歸入預備兵',who.replace('關','関').replace('會','会')+'が死亡し配下は予備兵に移る')
    elif key in EXPEDITIONS:
        effect=(f'漢中出征耗糧 {RAIDS[key]}%，優先攻向目標郡，勝負由實戰決定',
                f'漢中の兵糧を {RAIDS[key]}% 消費し目標郡を優先、勝敗は戦闘次第')
    elif key in RAIDS:
        effect=(f'本城損失現糧 {RAIDS[key]}%',f'対象都市の兵糧を {RAIDS[key]}% 失う')
    else:
        effect=('依史勢推進','史実に沿って進める')
    morale=SPIRIT.get(key,-6 if key in RAIDS or key in DEATH else -5 if key=='xuyou' else 0)
    if morale:
        effect=tuple(t+f' · 士氣 {morale:+d}' if i==0 else t+f' · 士気 {morale:+d}' for i,t in enumerate(effect))
    if len(sides)==2 and key not in SURRENDER:
        delta=10 if key in FRIENDLY else -8
        effect=tuple(t+f' · 外交 {delta:+d}' for t in effect)
    sources = [chapter]
    if key == 'guangyang':
        sources = ['後漢書/卷8']
    if key == 'zhuo':
        sources.extend(('三國志/卷36', '三國志/卷38'))
    if key == 'zhoumu':
        sources.append('後漢書/卷8')
    if key == 'southescort':
        sources.append('資治通鑑/卷061')
    if key == 'southcourt':
        sources.append('晉書/卷101')
    if key == 'ganlu':
        sources.extend(('晉書/卷002', '資治通鑑/卷077', '世說新語/賢媛'))
    row = dict(counts=[len(sides),len(s.cast),len(s.seats)],front=False,title=s.title,
                text=s.context,alternative=s.alternative,effect=effect,
                sources=[[name,'https://zh.wikisource.org/zh-hant/'+name] for name in sources])
    if key == 'ganlu':
        row['intro'] = (
            '「司馬昭之心，路人所知也。」曹髦決意親討司馬昭。王經苦諫，王沈、王業卻已出宮告密。宮中僅有數百人可用，還要拔劍登輦，親自出宮嗎？',
            '「司馬昭の心は道行く者さえ知っている」。曹髦は自ら司馬昭を討つと決めた。王経は諫めたが、王沈と王業はすでに宮中を抜け出し密告した。手勢はわずか数百人。それでも剣を抜き、輦に乗って出撃するか。')
    if key in YOUZHOU:
        row['opening'] = dict(year=s.start//12, month=s.start%12+1, sides=sides,
                              cities=[c for c,_ in s.seats], people=[p for p,_,_ in s.cast],
                              morale=morale, relation=delta if len(sides)==2 else 0)
    if key == 'xiyu':
        row['intro'] = (
            '鄯善、龜茲、于闐的使者越過流沙，帶著方物來到洛陽。西域久未通使，今可遣使回訪，重開往來。陛下意下如何？',
            '鄯善・亀茲・于闐の使節が砂漠を越え、貢物を携えて洛陽に参りました。西域との往来は久しく途絶えております。今こそ返使をお送りになってはいかがでしょうか。')
        row['sources'].append(['後漢書/卷88', 'https://zh.wikisource.org/zh-hant/後漢書/卷88'])
    return row


def refresh(file,start,end,rows):
    path=ROOT/'game'/file
    content=path.read_text()
    first=content.index(start)+len(start)
    last=content.index(end,first)
    new=content[:first]+'\n'+'\n'.join(rows)+'\n'+content[last:]
    if '--check' in sys.argv:
        if new!=content:
            raise SystemExit('Rebuild '+file)
    else:
        path.write_text(new)


def memorial(w):
    return dict(counts=[0,0,1], front=False, title=w.title, text=w.account,
                sources=[[w.source, SOURCES.get(w.source, 'https://zh.wikisource.org/wiki/'+w.source)]],
                works=dict(crew=w.crew, months=w.months, gold=budget(w, {}), grain=w.grain,
                           materials=w.materials))


if __name__=='__main__':
    refresh('events.js','// BEGIN work-scenes',' // END work-scenes',
            ['  '+k+':'+json.dumps(dict(city=w.city,title=w.title,gain=w.gain,**effect_details(k)),
                                   ensure_ascii=False,separators=(',',':'))+',' for k,w in PLANS.items()])
    refresh('serve.py','# BEGIN work-scenes','                   # END work-scenes',
            ["                   'works-"+k+"'," for k in PLANS])
    refresh('events.js','// BEGIN public-works',' // END public-works',
            ['  '+k+':'+json.dumps(memorial(w),ensure_ascii=False,separators=(',',':'))+','
             for k,w in EVENTS.items()])
    refresh('events.js','// BEGIN history-arc',' // END history-arc',
            ['  '+k+':'+json.dumps(entry(s),ensure_ascii=False,separators=(',',':'))+','
             for k,s in STORIES.items()])
    refresh('serve.py','# BEGIN history-arc','                   # END history-arc',
            ["                   '"+k.replace('_','-')+"'," for k in STORIES])
