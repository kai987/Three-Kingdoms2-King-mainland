"""Optional historical register. Years marked '?' are simulation estimates."""
from copy import copy
from dataclasses import replace
from functools import cached_property
from hashlib import sha256

# Stable key, display, residence, years, leadership/martial/intellect/politics/charm,
# primary source, distinguishing facts and search names. Never infer surnames
# from the husband's title or conflate two women sharing an honorific.
LEGACY_ROWS = (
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
# Append only. IDs 1248..1271 and their original save digest remain addressable.
ADDITIONS = (
 ('qiu','仇昭儀','wei','189?','243?',47,18,71,66,76,'三國志20','魏文帝曹丕昭儀，生東海定王曹霖。生卒年推定。','仇昭仪 仇氏'),
 ('liu','劉夫人','qiao','158?','188?',49,22,73,71,79,'三國志05','曹操妾，生曹昂、曹鑠與清河公主。早卒，丁夫人撫養曹昂。生卒年推定。','刘夫人 曹操劉夫人'),
 ('yuan','袁夫人','wujun','185?','253?',56,21,82,79,86,'三國志50','袁術女，孫權夫人。步夫人卒後自辭后位，所養子皆夭。生卒年推定。','袁氏 袁術女 袁术女'),
 ('zhou','周氏','danyang','207?','256?',52,24,75,72,81,'三國志53','周瑜之女，黃武四年孫登入聘為太子妃。生母未詳，生卒年推定。','周妃 周瑜女'),
 ('donggui','董貴人','yingchuan','180?','200',41,16,68,63,78,'後漢書10下','董承女，漢獻帝貴人。建安五年董承遇害後亦被殺。生年推定。','董贵人 董承女'),
 ('cai','蔡氏（羊衜妻）','taishan','189?','250?',51,20,81,77,79,'晉書34','蔡邕女，與蔡琰為姊妹。適泰山羊衜，生羊徽瑜、羊祜。夏侯霸降蜀後羊祜居母喪，生卒年推定。','蔡氏 蔡邕女 羊祜母 羊徽瑜母 羊衜妻 羊道妻'),
)
ADDITION_KEYS = tuple(row[0] for row in ADDITIONS)
ROWS = LEGACY_ROWS + ADDITIONS
PREFIX='historical-lady-'
IDS=frozenset(PREFIX+r[0] for r in ROWS)
SURNAMES={PREFIX+k:v for k,v in dict(qinghe='曹',mao='毛',guo='郭',langya='王',nanyang='王',
                                      huangfu=PREFIX+'huangfu',jiang=PREFIX+'jiang',wang=PREFIX+'wang').items()}
LEGACY_KIN=(
 ('parent_child','dong','historical-han-ling'),('parent_child',401,'xuncai'),('parent_child','jiang',205),
 ('parent_child',521,'qinghe'),('parent_child','wang',49),('parent_child',122,'hui'),
 ('sibling',241,'mu'),('parent_child',656,'zhang'),('sibling',622,'zhang'),
 ('parent_child','wu',557),('parent_child','wu',553),('parent_child','wu',576),
 ('parent_child','langya',542),('parent_child','nanyang',548),('parent_child',495,'quan'),
 ('parent_child',382,'zhu'),('parent_child',580,'zhu'),('parent_child','he',554))


KIN = LEGACY_KIN + (
    ('parent_child','qiu',533), ('parent_child','liu',510), ('parent_child','liu','qinghe'),
    ('parent_child',32,'yuan'), ('parent_child',379,'zhou'), ('parent_child',734,'donggui'),
    ('parent_child',327,'cai'), ('sibling',318,'cai'),
    ('parent_child','cai',858), ('parent_child','cai',860),
)


def posting(key, year, month):
    # The court in exile is not a retainer of its occupying warlord.
    if key == 'cai':
        return ('chenliu' if year < 213 else 'taishan'), 'wei'
    if key == 'donggui':
        date = year * 100 + month
        if date < 19512:
            return 'jingzhao', 'han'
        if date < 19607:
            return 'hedong', 'han'
        return ('henan' if date < 19609 else 'yingchuan'), 'han'
    if key == 'yuan' and year < 199:
        return 'jiujiang', 'yuan_shu'
    if key in ('yuan', 'zhou'):
        return ('wujun' if year < 211 else 'danyang'), 'wu'
    if key == 'liu':
        return 'henan', 'han'
    return ('yingchuan' if year < 204 else 'wei'), 'wei'


def opening_posts(data):
    # One pass per immutable opening. Existing garrisons and allocations
    # have priority. New entries begin with no troops.
    from .women_debut import SERVICE
    year = data['start_year']
    owners = data['initial_owners']
    seats = {owners[r['city']]: r['city'] for r in data['initial_officers'] if r.get('ruler')}
    result = []
    for key, _, _, b, d, *_ in ADDITIONS:
        if int(b.rstrip('?')) + SERVICE <= year < int(d.rstrip('?')):
            city, owner = posting(key, year, data['start_month'])
            if owners.get(city) != owner:
                city = seats.get(owner)
            if city and owners.get(city) == owner:
                result.append(dict(person_id=PREFIX+key, city=city, ruler=False))
    return result


def arrivals(catalog, state):
    # Compute once per entry pass, shared by minor and adult arrivals. Rebuild
    # after month changes, captures or deaths. Never infer a sponsor from the
    # occupier of a historical home, or carry the opening's owner into later years.
    from .women_debut import DEBUT
    result = {}
    homes = None
    for key in ADDITION_KEYS:
        pid = PREFIX + key
        ident = catalog.ids.get(pid)
        if ident is None or ident in state.officers:
            continue
        person = catalog.definitions[pid]
        if not person.birth_year + DEBUT <= state.year < person.death_year:
            continue
        if homes is None:
            homes = {}
            leaders = state.extension['leaders']
            for place in state.cities.values():
                # Prefer the current ruler's city if a scenario changes hands.
                rank = (leaders.get(place.owner) not in place.roster.officer_ids, place.id)
                if place.owner not in homes or rank < homes[place.owner]:
                    homes[place.owner] = rank
        city, owner = posting(key, state.year, state.month)
        if owner not in homes:
            owner = None
        elif state.cities[city].owner != owner:
            city = homes[owner][1]
        result[pid] = (city, owner)
    return result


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


def identity(parent, *, legacy=False):
    if legacy:
        return sha256(f'{parent}:historical-women-1:{LEGACY_ROWS}:{LEGACY_KIN}'.encode()).hexdigest()
    return sha256(f'{parent}:historical-women-2:{ROWS}:{KIN}'.encode()).hexdigest()


def apply(parent, *, legacy=False):
    rows = LEGACY_ROWS if legacy else ROWS
    catalog=copy(parent)
    for k,desc in vars(type(parent)).items():
        if isinstance(desc,cached_property):
            catalog.__dict__.pop(k,None)
    catalog.__dict__.pop('_wire_person_templates',None)
    data=catalog.data=dict(parent.data,historical_women=True)
    catalog.sha256=identity(parent.sha256, legacy=legacy)
    catalog.rules=replace(parent.rules,runtime_capacity=max(1248+len(rows),parent.rules.runtime_capacity))
    data['rules']=dict(data['rules'],runtime_capacity=catalog.rules.runtime_capacity)
    data['people']=list(data['people'])
    locations=data['appearance_locations']=dict(data['appearance_locations'])
    coverage=data['coverage']=dict(data['coverage'])
    for k in ('library','configured_profiles','health_configured','affinity_configured','new_history_profiles'):
        coverage[k]=coverage.get(k,0)+len(rows)
    data['officer_count']+=len(rows)
    for i,(key,name,city,b,d,lead,force,intel,gov,charm,book,note,aliases) in enumerate(rows):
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
        if key=='yuan':
            links.append('https://zh.wikisource.org/wiki/三國志/卷06')
        if key=='zhou':
            links.append('https://zh.wikisource.org/wiki/三國志/卷59')
        if key=='cai':
            links=['https://zh.wikisource.org/wiki/晉書/卷034',
                   'https://zh.wikisource.org/wiki/晉書/卷031',
                   'https://zh.wikisource.org/wiki/後漢書/卷84']
        if key=='liu':
            links.append('https://zh.wikisource.org/wiki/三國志/卷20')
        if key=='donggui':
            links=['https://zh.wikisource.org/wiki/後漢書_(四庫全書本)/卷102',
                   'https://zh.wikisource.org/wiki/後漢書/卷9']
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
    data['equipment_initial']=dict(data['equipment_initial'],**build_initials(data['people'][-len(rows):],[]))
    if not legacy:
        posts = opening_posts(data)
        if posts:
            resources, troops = parent.opening_garrisons
            catalog.opening_garrisons = resources, {**troops, **{r['person_id']: 0 for r in posts}}
            data['initial_officers'] = [*data['initial_officers'], *posts]
    catalog.index_people()
    catalog.index_geography()
    return catalog
