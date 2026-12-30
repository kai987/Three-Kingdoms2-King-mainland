"""February 184. Civil jurisdiction and military command are separate.

The seven Sili commanderies proxy for court control (Hou Hanshu 109).
Anping and Ganling joined the revolt in February (Hou Hanshu 8).
Province names locate the game's seats, including later proxy locations.
"""
from hashlib import sha256

COURT = frozenset('henan jingzhao henei hedong hongnong fengyi fufeng'.split())
REVOLT = frozenset(('anping', 'qinghe'))
# Each unaligned prefecture keeps its own stores. These are not player IDs.
PROVINCES = {
    '幽州': 'liaodong lelang shanggu dai liaoxi',
    '冀州': 'changshan zhongshan zhao julu hejian',
    '青州': 'qi beihai jinan lean',
    '徐州': 'donghai guangling',
    '兗州': 'shanyang jiyin dongping',
    '豫州': 'runan lu',
    '并州': 'xihe shangdang yanmen shangjun dingxiang',
    '涼州': 'jincheng tianshui wudu longxi xiping zhangye jiuquan dunhuang',
    '荊州': 'yiyang jiangxia nanjun changsha lingling guiyang wuling xiangyang wuchang yiling qichun',
    '揚州': 'danyang jiujiang yuzhang lujiang wujun kuaiji poyang luling hefei chaisang',
    '益州': ('hanzhong shujun bajun yunnan yongchang xincheng badong zitong guanghan wenshan '
           'baxi qianwei jiangyang hanjia zhuti yuexi zangke jianning xinggu fuling jiameng '
           'fuxian dangqu nanguang xicheng shangyong yinping'),
    '交趾': 'yulin cangwu nanhai gaoliang hepu jiuzhen rinan linhe',
}
PREFECTURES = {city: region for region, cities in PROVINCES.items() for city in cities.split()}
ISLANDS = {'zhuya': '朱崖', 'yizhou': '夷洲'}
SOURCE = 'https://zh.wikisource.org/wiki/後漢書/卷'


def opening(data, digest):
    if data['id'] != 'mainland184-02' or not data.get('han_court') or not data.get('youzhou_opening'):
        return digest
    owners = data['initial_owners']
    # Only fill the explicitly reviewed vacant seats. Never dislodge a garrison.
    for key in sorted(COURT | REVOLT):
        if owners.get(key) != 'neutral':
            continue
        owner = owners[key] = 'han' if key in COURT else 'yellow_turban'
        history = data['city_history'][key]
        note = ('以司隸七郡作朝廷直轄範圍，軍事控制為劇本推定。' if key in COURT else
                '二月安平、甘陵起事響應張角。以郡域代表響應區，不推定每座縣城均已失守。')
        history['opening'] = dict(owner=owner, basis='han_authorities_184', note=note)
        history['sources'] = [SOURCE + ('109' if key in COURT else '8'), *history.get('sources', ())]
        history.pop('neutral_label', None)

    for key in data['active_cities']:
        owner = owners[key]
        if key == 'luzon':
            continue  # Unfounded settlement, not a vacant prefecture.
        history = data['city_history'].setdefault(key, {})
        region = ''
        if key in COURT:
            kind = 'court'
        elif owner == 'yellow_turban':
            kind = 'yellow'
        elif owner in ('shu', 'wu'):
            kind = 'volunteer'
        elif owner in ('goguryeo', 'wuhuan') or key in ISLANDS:
            kind = 'tribe'
            region = ISLANDS.get(key, '')
        else:
            kind = 'official'
            if owner == 'neutral':
                region = PREFECTURES[key]
        if region:
            history['neutral_label'] = region + ('部族' if kind == 'tribe' else '漢官')
        history['authority_184'] = dict(kind=kind, owner=owner, region=region)

    scenario = data['main_scenario']
    summary = scenario['summary_i18n']
    summary['zh-Hant'] = ('司隸七郡列朝廷直轄，安平、甘陵響應黃巾。地方漢官各守其郡，未編入勢力的郡縣不向朝廷合併錢糧。'
                          + summary['zh-Hant'].replace('天水中立', '天水仍由地方漢官管治'))
    summary['ja'] = ('司隷七郡は朝廷直轄、安平と甘陵は黄巾に呼応。地方の漢官が守る独立の郡県は朝廷と物資を共有しません。'
                     + summary['ja'].replace('天水を中立にします', '天水は地方の漢官が治めます'))
    scenario['summary'] = summary['zh-Hant']
    data['han_authorities'] = 1
    return sha256(('han-authorities-1:' + digest).encode()).hexdigest()
