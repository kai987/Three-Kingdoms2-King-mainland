"""Japanese runtime notices retain real names, numbers and message meanings."""
import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake.errors import INVALID_SAVE_MESSAGE
from remake.transport_coordination import INVALID as INVALID_TRANSPORT_COORDINATION


def translate(text, data):
    """Exercise the resource contract, without a browser or game-state edits."""
    if text in data['exact']:
        return data['exact'][text]
    for row in data['patterns']:
        match = re.fullmatch(row['pattern'], text)
        if match:
            return re.sub(r'\$(\d+)', lambda token: translate(match.group(int(token.group(1))) or '', data),
                          row['replacement'])
    words = {**dict(data['terms']), **data['names'], **data['exact']}
    expression = '|'.join(re.escape(key) for key in sorted(words, key=lambda value: (-len(value), value)))
    return re.sub(expression, lambda match: words[match[0]], text) if expression else text


class MessageLocaleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / 'game/locales/messages-ja.json').read_text())
        cls.catalog = json.loads((ROOT / 'game/data/campaigns/217-07.json').read_text())
        if cls.catalog['schema']!='tk2-campaign-v1':raise AssertionError('Expected current campaign schema')

    def test_persistent_siege_messages_keep_stage_round_and_japanese_prose(self):
        for text, expected in [('接觸城砦守軍，進入攻城戰；請先選擇陣形。','城砦の守備隊'),('雙方主將接觸，進入單挑。','一騎討ち'),('請先完成目前的攻城戰。','攻城戦')]:
            self.assertIn(expected,translate(text,self.data))
        self.assertEqual(translate('217年7月上旬 攻城戰第23巡結束。',self.data),'217年7月上旬 攻城戦の第23巡が終了しました。')

    def test_battle_facility_conversion_and_occupation_preserve_actual_names_numbers(self):
        text='217年7月上旬 关羽接受籠絡，立即加入本軍；忠誠47。'
        self.assertEqual(translate(text,self.data),'217年7月上旬 関羽が籠絡に応じて直ちに自軍へ参加しました。忠誠は47です。')
        self.assertEqual(translate('关羽進入空城砦，攻方取得勝利。',self.data),'関羽が空いた城砦に入り、攻撃側が勝利しました。')
        for currency in ('金錢','資金'):
            self.assertEqual(translate(f'关羽使用戰場設施，花費{currency}50。',self.data),'関羽が戦場施設を利用し、資金50を消費しました。')
        for text in ['目前不能使用戰場設施。','君主不能被籠絡。','請為本方每隊士兵與主將各選擇一項有效命令。']:
            self.assertRegex(translate(text,self.data),'[ぁ-ゖァ-ヶ]')

    def test_all_runtime_game_errors_have_a_japanese_translation(self):
        checked = set()
        shared_messages = {'INVALID_SAVE_MESSAGE': INVALID_SAVE_MESSAGE}
        for path in (ROOT / 'source/remake').glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == 'GameError' and node.args):
                    continue
                message = node.args[0]
                if isinstance(message, ast.Constant) and isinstance(message.value, str):
                    text = message.value
                elif isinstance(message, ast.Name) and message.id in shared_messages:
                    text = shared_messages[message.id]
                else:
                    continue
                checked.add(text)
                self.assertIn(text, self.data['exact'], (str(path), node.lineno, text))
                self.assertNotEqual(text, translate(text, self.data))
        # Removed demo/old-engine branches no longer contribute error strings.
        # Every discovered current error above must still have a translation.
        self.assertGreaterEqual(len(checked), 50)
        self.assertTrue({'存档无效，当前进度未改变。','请选择有效的战役。',
                         '请选择本城健康的武将。','当前不是待处理的电脑回合。'}<=checked)
        self.assertIn(INVALID_TRANSPORT_COORDINATION, self.data['exact'])
        self.assertRegex(translate(INVALID_TRANSPORT_COORDINATION, self.data), '[ぁ-ゖァ-ヶ]')

    def test_port_and_canal_log_keeps_amounts_and_places(self):
        stamp = '208年10月中旬　'
        for message, fragments in (
                ('新都 → 合浦 · 沿岸靠泊 會稽，補給 30 糧，休整一日。', ('寄港', '兵糧を30', '1日休養')),
                ('新都 → 合浦 · 途經 高涼 沿岸遭襲，損兵 8。', ('高涼', '沿岸で襲撃', '兵8名')),
                ('睢陽渠 · 陳留 本旬支出 6 金，公帑補足 1 金。', ('陳留', '資金6', '公費で1'))):
            result = translate(stamp+message, self.data)
            self.assertTrue(result.startswith(stamp))
            for fragment in fragments:
                self.assertIn(fragment, result)

    def test_diplomacy_log_preserves_date_envoy_target_and_outcome(self):
        for command, japanese in [('親善', '親善'), ('同盟', '同盟'), ('歸還俘虜', '捕虜返還'),
                                  ('請求攻擊', '攻撃要請'), ('請求糧援', '食糧援助要請'), ('勸告投降', '降伏勧告')]:
            with self.subTest(command=command):
                self.assertEqual(translate(f'217年7月上旬 諸葛亮向孙权提出{command}，結果：達成。', self.data),
                                 f'217年7月上旬 諸葛亮が孫権に「{japanese}」を提案。結果：成立。')
        self.assertEqual(translate('諸葛亮向孙权提出歸還俘虜，結果：遭拒。', self.data),
                         '諸葛亮が孫権に「捕虜返還」を提案。結果：拒否。')
        self.assertEqual(translate('217年7月上旬 諸葛亮已出發親善，預計12日抵達對方君主所在都市。', self.data),
                         '217年7月上旬 諸葛亮が親善使節として出発しました。相手の君主がいる都市まで約12日です。')
        self.assertEqual(translate('諸葛亮向孙权提出親善，結果：未成。', self.data),
                         '諸葛亮が孫権に「親善」を提案。結果：不成立。')

    def test_all1083_officer_identities_keep_the_name_crosswalk(self):
        self.assertEqual(len(self.catalog['people']), 1083)
        ids = set()
        for person in self.catalog['people']:
            ids.add(person['person_id'])
            japanese = person['ability_source']['source_name']
            self.assertEqual(translate(person['name'], self.data), japanese)
            self.assertEqual(translate(japanese, self.data), japanese)
        self.assertEqual(len(ids), 1083)
        self.assertEqual(translate('乐𬘭', self.data), '楽綝')
        self.assertEqual(translate('马云𫘧', self.data), '馬雲騄')
        for source, target in {'宋建':'宋建', '吕兴':'呂興', '唐谱':'唐譜', '李统':'李統'}.items():
            self.assertEqual(translate(source, self.data), target)
            self.assertEqual(translate(target, self.data), target)
        self.assertEqual(translate('吴郡', self.data), '呉郡')
        self.assertEqual(translate('长安', self.data), '長安')

    def test_goguryeo_personal_names_and_regnal_titles_localize_separately(self):
        for name, title, japanese in (
                ('男武', '故国川王', '男武（故国川王）'),
                ('延优', '山上王', '延優（山上王）'),
                ('忧位居', '东川王', '憂位居（東川王）'),
                ('然弗', '中川王', '然弗（中川王）')):
            with self.subTest(name=name):
                self.assertEqual(translate(f'{name}（{title}）', self.data), japanese)

    def test_every_city_and_period_label_is_a_complete_japanese_name(self):
        for city in self.catalog['cities']:
            self.assertIn(city['name'], self.data['names'])
            for period in self.catalog.get('city_history', {}).get(city['id'], {}).get('names', []):
                self.assertIn(period['name'], self.data['names'])
        for source, japanese in {'犍为': '犍為', '临贺': '臨賀', '弘农': '弘農',
                                 '扶风': '扶風', '张掖': '張掖', '雁门': '雁門',
                                 '蕲春': '蘄春', '赵国': '趙国', '汉寿': '漢寿',
                                 '甘陵': '甘陵', '官渡': '官渡の戦い', '赤壁': '赤壁の戦い',
                                 '鱼复': '魚復', '房陵': '房陵', '味县': '味県', '宛温县': '宛温県',
                                 '建宁': '建寧', '兴古': '興古', '珠官': '珠官', '合浦': '合浦'}.items():
            self.assertEqual(translate(source, self.data), japanese)

    def test_latest_catalog_rule_notes_and_chronology_are_japanese_prose(self):
        for text in self.catalog['design_notes'] + [self.catalog['main_scenario']['city_chronology_note']]:
            with self.subTest(text=text):
                translated = translate(text, self.data)
                self.assertNotEqual(translated, text)
                self.assertRegex(translated, '[ぁ-ゖァ-ヶ]')

    def test_dlc_scope_notes_have_japanese_prose_without_changing_sources(self):
        data = json.loads((ROOT / 'game/data/campaigns/225-07.json').read_text())
        for text in data['design_notes']:
            self.assertIn(text, self.data['exact'])
            self.assertRegex(translate(text, self.data), '[ぁ-ゖァ-ヶ]')
        custom = json.loads((ROOT / 'game/data/campaigns/212-12.json').read_text())
        note = custom['main_scenario']['scope_note']
        self.assertIn(note, self.data['exact'])

    def test_battle_personnel_and_travel_messages_translate_captured_values(self):
        cases = {
            '217年7月中旬　张辽寻访赵云，招募未获应允，花费60金。':
                '217年7月中旬　張遼が趙雲を訪問。登用結果：拒否。資金60を消費しました。',
            '周瑜劝说张飞，转属成功，花费100金。':
                '周瑜が張飛を勧誘。結果：仕官先の変更に成功。資金100を消費しました。',
            '关羽攻击张辽，损兵17。': '関羽が張遼を攻撃。17の兵力損耗。',
            '十面埋伏触发，张辽损兵75。': '十面埋伏が発動。張遼に75の兵力損耗。',
            '诸葛亮与司马懿开始单挑。': '諸葛亮と司馬懿が一騎討ちを開始しました。',
            '本方突击，对方佯攻；体力损伤3/14。': '自軍：突撃、相手：陽動。体力損耗は自軍3／相手14。',
            '战果已结算，合计损兵217，劝降兵员32入城。': '戦果を精算しました。合計兵力損耗217、降伏兵32を都市に収容しました。',
            '221年8月　探索航行成功抵达夷洲，发现朱崖—夷洲海路，现已显示在地图上。':
                '221年8月　探索部隊が夷洲に到着。朱崖―夷洲航路を発見し、地図に表示しました。',
            '行军3因出发城失陷或人员退场取消。': '行軍3は出発都市の陥落、または参加武将の退場により中止されました。',
            '行军2到达成都，3将入城。': '行軍2が成都に到着。武将3人が入城しました。',
            '3将从汉中出发，至长安约323.8公里、44日，5旬后到达（每旬10天），预装随军粮53，按实际行军日数持续消耗。':
                '武将3人が漢中から出発。長安まで約323.8km・44日、5旬後に到着予定です（1旬10日）。携行兵糧53を積み込み、実際の行軍日数に応じて消費します。',
            '行军2退回未耗随军粮13。': '行軍2の未消費の携行兵糧13を返却しました。',
            '行军2未耗随军粮13随原城失陷。': '行軍2の未消費の携行兵糧13は、出発都市の陥落により失われました。',
            '请选择仍在本方行军队列中的部队。': '現在も自勢力の行軍隊列にいる部隊を選択してください。',
            '行军补给队只能运送兵粮。': '行軍部隊への補給隊は兵糧だけを輸送できます。',
            '部队已移动，请重新选择实际会合城池。': '部隊が移動したため、実際に合流できる都市を選び直してください。',
            '本城已满99人，招募未执行。': 'この都市は定員99人に達しているため、登用は行いませんでした。',
            '214年10月上旬　宋建于本月到达史料记载的寿命边界，释放兵员300归原城。':
                '214年10月上旬　宋建が今月、史料に記された寿命の境界に達しました。兵300を元の都市に返しました。',
            '184年11月上旬　北宫伯玉起兵事件已结算：势力已成立。':
                '184年11月上旬　北宮伯玉の挙兵判定：勢力が成立しました。',
            '宋建起兵事件已结算：城池已被占领。':
                '宋建の挙兵判定：都市は既に占領されています。',
            '北宫伯玉起兵事件已结算：领袖已被登用、离世或不在当地待访。':
                '北宮伯玉の挙兵判定：指導者は登用済み・死去・現地不在のいずれかです。',
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(translate(source, self.data), expected)

    def test_storm_and_special_route_numbers_survive_japanese_display(self):
        source = ('221年8月　行军1遭遇西南季风顺风及暴风雨：全程减员80–90%，'
                  '全程兵员由999减至109，伤亡890；减员只结算一次。')
        result = translate(source, self.data)
        self.assertEqual(result, '221年8月　行軍1：南西季節風・追い風と暴風雨：全行程の兵力損耗80–90%。全行程の兵力999→109、損耗890。損耗の精算は一度のみ。')
        self.assertEqual(translate('子午谷暴雨：减员50%', self.data), '子午谷の豪雨：兵力損耗50%')
        self.assertEqual(translate('阴平险道：全军最终余三分之一', self.data), '陰平の険路：到着時の兵力は出発時の3分の1')
        result = translate('3将从汉中出发，至长安约323.8公里、44日，5旬后到达（每旬10天），耗粮15。', self.data)
        self.assertEqual(result, '武将3人が漢中から出発。長安まで約323.8km・44日、5旬後に到着予定です（1旬10日）。兵糧15を消費しました。')

    def test_message_resource_rebuild_is_deterministic_and_does_not_edit_catalog(self):
        path = ROOT / 'game/locales/messages-ja.json'
        before = path.read_bytes()
        catalogs = sorted((ROOT / 'game/data/campaigns').glob('*.json'))
        self.assertEqual(len(catalogs),30)
        original = {path:path.read_bytes() for path in catalogs}
        subprocess.run([sys.executable, '-B', 'game/build_message_locales.py'], cwd=ROOT,
                       check=True, capture_output=True)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual({path:path.read_bytes() for path in catalogs}, original)


if __name__ == '__main__':
    unittest.main()
