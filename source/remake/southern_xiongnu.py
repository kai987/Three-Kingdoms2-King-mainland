"""Dated southern court and field retinue. No new commandery or map polygon."""

from . import grain_units

FACTION = 'south_xiongnu'
QIANGQU, QUBEI = 'world-xiongnu-chief', 'world-xiongnu-guard'
YUFULUO, HUCHUQUAN, LIUBAO = ('san14-candidate-'+n for n in ('0081','0306','0954'))
# Fixed slots follow the v10 frontier pairs. Lifetimes except Qiangqu's death,
# initial strength and attributes are scenario estimates.
PEOPLE = {
    QIANGQU: (1236,'羌渠',133,179,188, (70,61,60,59,72)),
    QUBEI: (1237,'去卑',161,184,229, (78,74,66,61,72)),
}
SOURCES = ['https://ctext.org/hou-han-shu/nan-xiong-nu-lie-zhuan/zh',
           'https://zh.wikisource.org/wiki/資治通鑑/卷061',
           'https://zh.wikisource.org/wiki/三國志/卷01','https://zh.wikisource.org/wiki/晉書/卷101']
CAMP = ('借西河或上郡的中立據點表示南庭及在外部眾。美稷與河東平陽並非圖上郡治，營地、兵力與生年為推定。',
        '西河または上郡の中立拠点を南庭・出征部隊の仮営地とします。美稷や河東の平陽の実際の位置とは異なります。兵力・生年は推定です。')
FIVE = ('呼廚泉留魏，去卑監國。五部逐步編入并州，分置年份未詳。駐地、兵力為推定。',
        '呼厨泉は魏に留まり、去卑が監国となりました。五部の編成年は不詳で、駐屯地と兵力は推定です。')


def opening(data):
    """One compact plan is shared by the chapter selector and campaign start."""
    date = data['start_year'] * 100 + data['start_month']
    if not data.get('main_scenario') or data['main_scenario'].get('group') == 'if' or date >= 27901:
        return None
    owners = data['initial_owners']
    free = {r['person_id'] for r in data['initial_free_officers']}
    if date < 21607:
        city = next((k for k in ('xihe','shangjun') if owners.get(k)=='neutral'), None)
        chief = QIANGQU if date < 18803 else YUFULUO if date < 19501 else HUCHUQUAN
        if not city or (chief != QIANGQU and chief not in free):
            return None
        group = [chief, QUBEI] + [p for p in (YUFULUO, HUCHUQUAN, LIUBAO) if p in free and p != chief]
        posts = {p: [city, n] for p,n in zip(group,(1200,650,550,400))}
        captain = {QIANGQU:'羌渠', YUFULUO:'於夫羅', HUCHUQUAN:'呼廚泉'}[chief]
        faction = dict(id=FACTION, name='南匈奴', captain=captain, city=city, world_realm=True,
                       standard=['匈',0,1], color='#963d69', initial_officers=len(group), ruler_person_id=chief)
        stocks = dict(data['initial_city_resources'][city], cities=1, troops=sum(n for _,n in posts.values()))
        stocks['grain'] *= grain_units.CURRENT
    else:
        if owners.get('taiyuan') != 'wei':
            return None
        faction, stocks = None, None
        posts = {}
        if date < 22901:
            posts[QUBEI] = ['taiyuan',0]
        if HUCHUQUAN in free and owners.get('wei') == 'wei':
            posts[HUCHUQUAN] = ['wei',0]
        if LIUBAO in free:
            posts[LIUBAO] = ['taiyuan',0]
        if not posts:
            return None
    return dict(faction=faction, stocks=stocks, posts=posts, added=len(PEOPLE.keys() & posts.keys()),
                note=list(CAMP if faction else FIVE))


def configure(data):
    data['frontier_diplomacy'] = 1
    plan = opening(data)
    if not plan:
        return
    faction, posts = plan['faction'], plan['posts']
    data['steppe_posts'] = list(posts)
    seat = faction['city'] if faction else 'taiyuan'
    history = data['city_history'].setdefault(seat,{})
    for field, note in zip(('detail','detail_ja'),plan['note']):
        history[field] = (history.get(field,'')+' '+note).strip()
    history.setdefault('sources',[]).extend(dict(url=url,note=plan['note'][0]) for url in SOURCES)
    if faction:
        data['steppe_camp'] = seat
        data['initial_owners'][seat] = FACTION
        # Later members join a surviving court, using the ordinary vacancy checks.
        for candidate in (HUCHUQUAN, LIUBAO):
            if candidate not in posts:
                for window in data['appearance_windows'].get(candidate, ()):
                    window.update(city=seat, faction=FACTION)
        data['factions'].append(faction)
        data['initial_governors'][seat] = dict(person_id=faction['ruler_person_id'],source=SOURCES[0])
    data['initial_free_officers'] = [r for r in data['initial_free_officers'] if r['person_id'] not in posts]
    for person,(city,troops) in posts.items():
        ruler = bool(faction and faction['ruler_person_id']==person)
        if person in PEOPLE:
            ident,name,birth,service,death,values = PEOPLE[person]
            stats = dict(zip(('leadership','martial_strength','intellect','politics','charisma'),values))
            data['people'].append(dict(person_id=person,name=name,runtime_id=ident,birth_year=birth,
                service_year=service,death_year=death,chronology_basis='southern_xiongnu_estimate',
                portrait_policy='generated',profile=dict(health_max=85,martial_strength=values[1],
                intellect=values[2],virtue=values[4],terrain_affinity=0,source_stats=stats,basis={})))
            data['officer_count'] += 1
            data['appearance_windows'][person] = []
            data['equipment_initial'][person] = dict(weapon_id=0,armor_id=0,basis='southern_xiongnu_estimate')
        else:
            data['era_assignments'][person].update(faction=data['initial_owners'][city],city=city,
                status='ruler' if ruler else 'serving',placement_basis='southern_xiongnu')
        if ruler:
            data['faction_rulers'][FACTION] = next(p['runtime_id'] for p in data['people'] if p['person_id']==person)
        data['initial_officers'].append(dict(person_id=person,city=city,troops=troops,ruler=ruler,
                                              resolve_death_year=False))
