"""Optional historical register. Years marked '?' are simulation estimates."""
from copy import copy
from dataclasses import replace
from functools import cached_property
from hashlib import sha256

# Stable key, display, residence, years, leadership/martial/intellect/politics/charm,
# primary source, distinguishing facts and search names. Never infer surnames
# from the husband's title or conflate two women sharing an honorific.
ROWS = (
 ('dong','董太后','henan','130?','189',68,26,76,77,74,'後漢書10下','漢靈帝生母，撫養皇子劉協，居永樂宮。','董太后 孝仁皇后 永樂太后'),
 ('fu','伏壽','henan','180?','214',52,19,84,79,82,'後漢書10下','漢獻帝皇后，曾致書父親伏完，後遭曹操廢黜。','伏寿 伏皇后'),
 ('tang','唐姬','yingchuan','173?','214?',34,16,71,63,83,'後漢書10下','弘農王劉辯妃，王死後返鄉，後由獻帝迎還。','弘農王妃'),
 ('huangfu','皇甫規夫人','anding','153?','191?',36,18,87,81,88,'後漢書84','安定皇甫規之妻，能文善草書，拒董卓逼婚。本姓失載。','皇甫规夫人 皇甫規妻'),
 ('xuncai','荀采','yingchuan','168?','189?',38,17,86,73,80,'後漢書84','字女荀，荀爽之女、陰瑜之妻，聰敏有才藝。','女荀'),
 ('jiang','姜敘之母','tianshui','143?','213',78,28,83,72,89,'三國志25','勉勵姜敘與楊阜等起兵討馬超，冀城反擊後遇害。本姓失載。','姜叙之母 姜母'),
 ('ding','丁夫人','chenliu','154?','217?',46,18,72,69,83,'三國志05','曹操原配，撫養曹昂。曹昂戰死後與曹操離絕。','丁氏'),
 ('qinghe','清河公主','qiao','186?','245?',50,22,73,68,76,'三國志09','曹操之女，嫁夏侯楙，捲入夏侯氏兄弟間的家事。','清河長公主 曹氏'),
 ('mao','明悼毛皇后','henei','204?','237',43,16,69,65,80,'三國志05','河內人，曹叡為平原王時入侍。太和元年立為皇后。','毛皇后 毛氏'),
 ('guo','明元郭皇后','xiping','207?','264',74,26,89,91,85,'三國志05','西平人，魏明帝繼后，後為皇太后，歷曹芳、曹髦及曹奐三朝。','郭太后 郭皇后'),
 ('wang','王經之母','qinghe','184?','260',59,19,84,74,87,'三國志04','曾勸王經知止。高貴鄉公遇害後，母子同受刑。本姓失載。','王经之母 王母'),
 ('hui','夏侯徽','qiao','211','234',62,24,91,83,84,'晉書031','字媛容，夏侯尚之女、司馬師元配，頗有識度。','景懷皇后 媛容'),
 ('yan','鍾琰','yingchuan','231?','295?',43,16,89,77,86,'晉書096','字琰，鍾繇曾孫女、王渾之妻，幼能屬文，博覽典籍。','钟琰 鍾氏'),
 ('mu','吳皇后','shujun','182?','245',58,25,79,81,85,'三國志34','吳壹之妹，先嫁劉瑁，後為劉備皇后，諡穆。','吴皇后 穆皇后 吳穆皇后'),
 ('zhang','張皇后','shujun','221?','277?',51,28,72,74,79,'三國志34','張飛次女，敬哀皇后之妹，延熙元年立為劉禪皇后。','张皇后 張飛次女 後主張皇后'),
 ('wu','吳夫人','wujun','156?','202',76,32,86,91,92,'三國志50','孫堅正妻，孫策、孫權生母。孫權初掌江東時協助軍國政事。','吴夫人 孫破虜吳夫人 武烈皇后'),
 ('xie','謝夫人','kuaiji','183?','207?',34,19,68,65,81,'三國志50','會稽山陰人，謝煚之女，孫權早年配偶。','谢夫人 孫權謝夫人'),
 ('xu','徐夫人','wujun','184?','232?',51,22,81,73,82,'三國志50','吳郡富春人，徐琨之女，入孫權家後養育孫登。','孫權徐夫人 徐琨女'),
 ('langya','琅邪王夫人','danyang','205?','244?',50,19,76,72,82,'三國志50','孫權夫人，孫和生母，捲入吳宮儲位之爭，追尊大懿皇后。','琅琊王夫人 大懿皇后'),
 ('nanyang','南陽王夫人','danyang','213?','246?',42,15,71,69,79,'三國志50','南陽人，孫休生母，後居公安，追尊敬懷皇后。','南阳王夫人 敬懷皇后'),
 ('quan','全皇后','danyang','241?','302?',51,19,82,76,84,'三國志50','全尚之女，孫亮皇后，孫亮被廢後隨其遷居。','全夫人 全氏'),
 ('zhu','朱皇后','wujun','238?','265',44,17,73,71,82,'三國志50','朱據與孫魯育之女，為孫休皇后，孫皓時被逼身亡。','朱夫人 景皇后'),
 ('he','何姬','danyang','225?','280?',55,21,79,75,80,'三國志50','丹陽句容人，孫和妾，孫皓生母，後被尊為皇太后。','何太后 昭獻皇后'),
 ('teng','滕皇后','danyang','245?','290?',45,17,75,68,78,'三國志50','滕牧之女，孫皓皇后。吳亡後隨孫皓遷往洛陽。','滕夫人 滕氏'),
)
PREFIX='historical-lady-'
IDS=frozenset(PREFIX+r[0] for r in ROWS)
SURNAMES={PREFIX+k:v for k,v in dict(qinghe='曹',mao='毛',guo='郭',langya='王',nanyang='王',
                                      huangfu=PREFIX+'huangfu',jiang=PREFIX+'jiang',wang=PREFIX+'wang').items()}
KIN=(
 ('parent_child','dong','historical-han-ling'),('parent_child',401,'xuncai'),('parent_child','jiang',205),
 ('parent_child',521,'qinghe'),('parent_child','wang',49),('parent_child',122,'hui'),
 ('sibling',241,'mu'),('parent_child',656,'zhang'),('sibling',622,'zhang'),
 ('parent_child','wu',557),('parent_child','wu',553),('parent_child','wu',576),
 ('parent_child','langya',542),('parent_child','nanyang',548),('parent_child',495,'quan'),
 ('parent_child',382,'zhu'),('parent_child',580,'zhu'),('parent_child','he',554))


def present(state):
    return any(i in state.officers and state.officers[i].person_id in IDS
               for i in range(1248,1248+len(ROWS)))


def family():
    def pid(k):
        if isinstance(k,int):
            return f'san14-candidate-{k:04d}'
        return k if k.startswith('historical-') else PREFIX+k
    for kind,a,b in KIN:
        yield kind,pid(a),pid(b)


def identity(parent):
    return sha256(f'{parent}:historical-women-1:{ROWS}:{KIN}'.encode()).hexdigest()


def apply(parent):
    catalog=copy(parent)
    for k,desc in vars(type(parent)).items():
        if isinstance(desc,cached_property):
            catalog.__dict__.pop(k,None)
    catalog.__dict__.pop('_wire_person_templates',None)
    data=catalog.data=dict(parent.data,historical_women=True)
    catalog.sha256=identity(parent.sha256)
    catalog.rules=replace(parent.rules,runtime_capacity=max(1272,parent.rules.runtime_capacity))
    data['rules']=dict(data['rules'],runtime_capacity=catalog.rules.runtime_capacity)
    data['people']=list(data['people'])
    locations=data['appearance_locations']=dict(data['appearance_locations'])
    coverage=data['coverage']=dict(data['coverage'])
    for k in ('library','configured_profiles','health_configured','affinity_configured','new_history_profiles'):
        coverage[k]=coverage.get(k,0)+len(ROWS)
    data['officer_count']+=len(ROWS)
    for i,(key,name,city,b,d,lead,force,intel,gov,charm,book,note,aliases) in enumerate(ROWS):
        pid=PREFIX+key
        birth,death=int(b.rstrip('?')),int(d.rstrip('?'))
        stats=dict(leadership=lead,martial_strength=force,intellect=intel,politics=gov,charisma=charm)
        profile=dict(health_max=80,martial_strength=force,intellect=intel,virtue=charm,terrain_affinity=0,
                     source_stats=stats,basis={k:'historical_game_design' for k in
                                              ('health_max','martial_strength','intellect','virtue','terrain_affinity')})
        locations[pid]=city
        title=book.rstrip('0123456789下')
        link=f'https://zh.wikisource.org/wiki/{title}/卷{book[len(title):]}'
        links=[link]
        if key=='wang':
            links.append('https://zh.wikisource.org/wiki/世說新語/賢媛')
            note+=' 勸止一事見《世說新語·賢媛》。'
        reference=dict(kind='historical_authorial_game_design',source_urls=links,
                       notes=f'{note} 見《{title}》卷{book[len(title):]}。五項能力與登場地為遊戲設定。')
        record=dict(note=note,source=book,birth=b,death=d)
        data['people'].append(dict(person_id=pid,runtime_id=1248+i,name=name,profile=profile,
            birth_year=birth,service_year=birth+15,death_year=death,aliases=aliases.split(),
            chronology_basis='historical_estimates',politics_source='estimated',ability_source=reference,configuration=dict(history=record)))
    from .equipment import build_initials
    data['equipment_initial']=dict(data['equipment_initial'],**build_initials(data['people'][-len(ROWS):],[]))
    catalog.index_people()
    catalog.index_geography()
    return catalog
