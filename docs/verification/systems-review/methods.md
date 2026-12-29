# 复核与证据

[返回审查](README.md) · [冻结范围与输入](plan.json) · [文件摘要](SHA256SUMS) · [脚本](../../../tools/systems-review/)

本轮把“合并、简化、优化和逻辑审查”理解为找出问题并提供实现建议。没有启动经济准入或发布流程。所有操作使用隔离新局与临时浏览器配置。基准代码是 11b659be，审查分支仅增加文档、证据和复测工具。对照源码需要本地已有 plan.json 中的两个提交。以下命令从仓库根目录运行，使用项目现有开发环境，Python 3.13.16、Node 23.7.0、Playwright 1.64.1。

## 数据与边界

- [开发版构建记录](tests/build.json)有 4,852 个文件。繁中分别检查原粮产、⑲，日文检查⑲。234 年二月、全图、蜀汉、成都、种子 18402。每个配置使用独立页面，桌面 1440×900、窄屏 390×844。每一页签每种宽度各取一次主样本，11×2＋15×2＋15×2＝82。询价前后和开局截图另计。[原粮产](zh-Hant-0.json) · [繁中⑲](zh-Hant-25.json) · [日文⑲](ja-25.json)
- 另做[键盘和小屏压力测试](stress.json)，新增 320×700 以检查长数字。界面信号包括焦点、表格文字行数、选项名、控件包围盒、页面异常和可访问名称快照。CSS 像素是布局尺寸，不能代替手指命中实测。未做真机、屏幕阅读器、全色弱及完整 WCAG 认证。此前人工走查中见过窄屏数字拆行。主样本未重复此现象，另列 320 像素的独立结果。
- UI 中进入⑲使用游戏自己的选项，定向引擎实验沿用 [tax-long 参数](../tax-long/plan.json)及[完整规则](../map-567/rules.json)，覆盖 taxation=5、fiscal_balance=4、faction=shu。208 年家庭试验另用基本规则并启用 households。184 年和更多开局由回归与既有观战档覆盖。文中的“高级功能”指本次选择的组合，不能推断所有新旧档均默认开启。
- [源码比对](compare.json)按两个 Git 提交中的语句定位。空数组表示未命中相同文本。相同语句不证明同一路径在默认玩法中可达。尤其食品、民市补俸和⑲代付不适合直接归于已发布版。历史地理与美术未做逐条考据或逐像素验收。未做全量 CI 和新一轮长期仿真。

## 定向复测

按[回合规则](../../testing.md#回合結算與計算複用規則)区分正式命令与隔离阶段。12 项结果连续执行两轮，原始 JSONL 逐字节相同。复核用脚本断言当时实际观察到的行为，**不能将这些断言作为后续正确性标准**。

|记录键|变动的输入与观测边界|
|---|---|
|trade|未改库存。取第一组可跨两渠道购买且货市路程超过 10 天的城对，真实外交命令后再次询价并提交真实货市命令。分别记录两次库存、命令书与未交付单数|
|regional、headquarters|手动设满仓，通过正式命令买一批，传入在途订单的最小 JS 地图输入。独立调用收成与货运阶段，连续两次推进一张 7 天订单，统计结案次数，运行仓储校验。未在此样本运行其他消耗阶段|
|regionalTurn、hqTurn|满仓后连续四次重新询价购买，每次三批。存读后执行 end_turn、ai 和必要的 arrivals，核对四次交割。再存读与比对。两项结束时均为第二旬城池阶段|
|reserved|仅设成都库存 2,500，经正式 hold 和买粮命令检查前后实存、可动、封存|
|return|设出资与收货城余额并提供模拟短缺量，重复发单两次，仅产生一单。直接调用原地返运，再推进两次，仅结案一次。没有模拟玩家提前获准点击退运|
|products、service|一项给成都增加牲畜并调用真实食品报价、发货方法。另一项将丝帛调至四批，测普通自动销售和补俸筹款。未宣称两项均为开局自动行为|
|fleet、wind|构造到岗船队和两旬运粮状态，依次结算。季风试验仅调换航段记录方向，读取双向路网，不改文件|
|family|沿用[既有家庭测试](../../../tests/test_remake_households.py#L107)的提前出生与年龄夹具，重复调用同月结算，经正常命令同步装备、存读后检查名册、继承与资格|

## 执行与复算

先准备[项目测试环境](../../testing.md)和 tools/browser-tests 的 Chromium。浏览器脚本使用 127.0.0.1 的本地静态构建，不会写入现有游戏存档。

```sh
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export NODE_PATH="$PWD/build/m325/node_modules"
a=docs/verification/systems-review
b=build/systems-review/recheck
mkdir -p "$b"
shasum -a 256 -c "$a/SHA256SUMS"
python3 tools/systems-review/check.py
python3 tools/systems-review/probe.py > "$b/probes.jsonl"
cmp "$b/probes.jsonl" "$a/probes.jsonl"

d=docs/verification/grain-security
shasum -a 256 -c "$d/SHA256SUMS"
python3 tools/grain-security/report_security.py "$d/raw" "$b/report"
diff -rq "$d/report" "$b/report"
python3 tools/systems-review/compare.py "$b/report" > "$b/compare.json"
cmp "$b/compare.json" "$a/compare.json"

GITHUB_SHA=11b659be1a23c8b23fc531bc524c7f11cfdc4c09 python3 game/build_web.py --output "$b/site"
python3 -m http.server 8976 --bind 127.0.0.1 --directory "$b/site"
```

另开终端，运行以下两条命令，完成后停止上述本地服务。截图字体和抗锯齿可能随环境变化。

```sh
node tools/systems-review/screens.cjs build/systems-review/recheck/ui
node tools/systems-review/screens.cjs build/systems-review/recheck/stress --deep
```

## 回归结果与保留项

[第一组 249 项](tests/regression.txt)、[第二组 156 项](tests/extended.txt)均通过。包括换旬、执行次数、同旬连续行动、经济、灾害、场景、军务、战斗、事件和存读相关测试。[浏览器记录](tests/browser.log)未出现页面异常。[观战复算](tests/balance.log)原指标命中，整体准入为否，逐局原因见[前轮证据](../grain-security/README.md)。

Node 共 14 个脚本，13 个通过。[第一组](tests/unit.log) · [第二组原始失败](tests/extra.log) · [继续独立执行的其余检查](tests/more.log)。运输委任输入 999，测试要求 99，实际 100。[前端](../../../game/domestic.js#L385)与[引擎](../../../source/remake/logistics.py#L299)上限均为 100，[测试](../../../tests/test_remake_delegation_ui.cjs#L102)有三处旧断言。仅通过管道在内存中将这三处改为 100 后[诊断通过](tests/diagnostic.log)，原测试保留为失败。建议更新三处预期并补 99 旧档、100 边界、101 拒绝与切换语言用例。

```sh
# 在 bash 或 zsh，沿用上面的环境变量
python3 -m unittest -v test_remake_{industry,food,households,grain_security,production_trade,diplomacy,march_supply,personnel_reservation,battle_supply,public_granary,strategy,strategic_ai,fiscal,march_save_compat,fire_supply_ai,hazard_marches}
python3 -m unittest -v test_remake_{battle_command,battle_objectives,battle_siege,command_books,delegation_replay,disaster_costs,han_court,training,mining,winter_agriculture,historical_succession,dated_events}
for t in tests/test_remake_{autosave,strategy,development_supply_ui,march_supply,diplomacy_ui,command_books,order_confirm,events,delegation_ui,battle_controls,battle_view,save_transfer,cloud_save,observer_rss}.cjs
do
  node "$t" || echo "failure $t"
done
```

初次界面脚本误从配置顶层取剧本编号，三组在进入剧本前超时，修正为 ui.opening 和 ui.city 后全部重采。早期仅 end_turn 的探查停在 AI 阶段，后续纳入 ai 与 arrivals。家庭夹具直接插入子女后跳过装备同步导致试读失败，补正常事务后重取。上述开发中断均未纳入正式样本。旧摘要清单须从仓库根目录核验，误在子目录运行的检查已排除。归档日志中工作目录替换为相对路径。
