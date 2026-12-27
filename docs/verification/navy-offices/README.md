# ㉒ 至 ㉔ 水军、任职与委任验收

从 [㉑ 开发基线](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/5408ac55d6e011938014356d7dad652e0808a8ad) 继续。[冻结输入与门槛](plan.json) · [系统审查](../systems-review/README.md) · [复算脚本](../../../tools/navy-offices/verify.py)

新局在「農政試行」选择㉒、㉓或㉔，后者包含前面的规则。预设关闭，旧存档不补写新字段。使用 API 新开局时，先满足㉑的条件，再传入整数 `operational_rules`。这项选择独立于「家族」开关。要实际生育子女，还需启用家族。验收仅限技术规则，未做长期经济准入。

## ㉒ 水军

- 「軍議 → 水軍」先选己方目的港和护粮任务。可装上限取船舱容量、出发地可动粮扣除全程船粮、目的地预计空位三者的最小值。预计空位已扣除有效在途订单、运输队、护粮船和待领粮。确认时按实际航线重算目的港、航程和船粮。无效报价、没有正数可装量或超载时，均不耗书、不扣粮。
- 出航扣一张命令书，实载与船员口粮分账。每次换旬的军议结算先处理水军，再推进货市。船粮每航行一旬扣一次，同旬重复调用不再推进。到港按实际仓容卸货，余货在船上等待，下旬只补卸。同航段多船按稳定舰队编号处理。失去母港或沉没时登记尚存货粮与船粮损失。
- 撤回沿用即时返港。目的城易主、航线失效、主将离队时取消任务。未消耗部分回母港，放不下的粮暂存在港口，下一次水军结算重试。受命令后人员变更影响、在无仓容上下文的同步阶段取消任务时，先入港口暂存。归属变更不把暂存粮记给新主。
- 巡逻船须本旬给粮、到位、船体完好可用、水手足额、主将在职在城、港口归属符合任务。撤回即失效。商队仍先检查外交和道路通行权。巡逻只影响符合条件的商队首旬集结。
- 粮食图和军议战况分列船运、待卸和商队。停卸货物仍有实体，不重复计作预计到达。给养不进入目的地库存。

### 涪陵至巴东实测

[对照数据](probe.jsonl)使用 234 年二月全图、蜀汉、种子 18402，指定一艘粮船，实际河段 15 天。先让已到位的巡逻船在零粮时结算。两版均报欠粮，㉑仍给商队保护，㉒取消保护。随后固定两地初始库存，单独推进水军，第一旬结束后给出发城另加 8,800 粮。

|㉒时点|涪陵|船舱|余船粮|巴东|已订未到|
|---|---:|---:|---:|---:|---:|
|出发前|20,000|0|0|500|0|
|刚离港|17,768|2,200|32|500|2,200|
|一旬后|17,768|2,200|16|500|2,200|
|两旬后|26,568|0|0|2,700|0|

另用 400 粮小额订单复查，途中补粮没有增大交付量。满仓、两船共用仓位、易主、撤回、断交、同旬重入、真实换旬及读档见[专项测试](../../../tests/test_remake_operations.py)。未把模拟损失当作完整海战胜负测试。

[繁中实机](browser/screens/zh-Hant-30-loaded.jpg) · [日文实机](browser/screens/ja-30-loaded.jpg) 使用独立浏览器上下文，导入本地测试存档。尝试装 2,201 粮会禁用出航。改装 137 粮，另备船粮 32，两种语言都显示合计 169。可动粮依次为 41,750、41,581、41,750。

## ㉓ 服役资格

208 年十月魏，种子 18402，520 与 815 结婚。测试提前家庭日历并固定出生抽取，沿用真实的出生、成年、入仕和读档过程。全图编号为 `clerk-000066`。㉒、㉓均只入籍一次，均保留五职资格。㉓开始允许该子女担任军团都督、水军主将及军备官。普通文吏不能借字符串编号取得军事指挥权，仍可担任民职。

该次验收按当时的十八岁入仕。现行规则核对家族子女记录、出生月份一致、年满十五岁且已入仕，见[家族与长期验证](../population-balance/README.md)。另查归属、健康、在职、在城及出征状态。角色已有舰队时不得再领一支。资格用于名单、提交、自动选任和存档检查。读档保留暂时不能履职的在籍身份，实际出勤须重新判定。五职评分不增加收益。

## ㉔ 委任

[繁中界面](browser/screens/zh-Hant-30-rights.jpg) · [日文界面](browser/screens/ja-30-rights.jpg) · [小窗口](browser/screens/zh-Hant-30-compact.jpg)

「軍議 → 委任」每项按势力预设、所属军团、本城例外依次覆盖。选择沿用上层并保存即可删除本层例外。调权本身免费。显示各职实际负责人、军团都督、监造、资金和口粮留存、可用命令书、各项权限来源及当前条件。月末选城、其他行动消耗和新战事仍可能改变执行结果。

|权限|执行边界|
|---|---|
|工坊与采购、食品、余粮、欠俸筹款|四项默认关闭，可在各层单独开启。「生产」页本城经营同时改这四项本城例外。|
|民市售余货、开发、登用、募兵、训练|五项限制原有方针与军团指令。允许后仍需相应方针、人员和预算。|
|一键委任、停止|同时调整主管方针及四项经营的势力预设，保留军团和城池例外。单独套用勾选只改主管与方针。|
|另行授权|军令、婚姻、宣战和战略军械出口不在九项授权内。军团守备另受募兵许可限制。|

日常代售每种至少留四批，耗一书。欠俸时另行判断筹款权，每种至少留一批，沿用月结免书。两者均遵守更高的指定自留量和本城民市额度。蜀郡仅备四批丝帛的测试中，㉓本城经营允许筹款 60 金。㉔只开工坊时收入 0，授权筹俸后售出三批、入账 60 金、余一批。页面按月分列两种代售的商品、批数与收入。

### 结算和索引

换旬沿用玩家与观战共同的军议入口。水军按旬，自动售货用本城市场余量，军团以治所和旬号判重。所有权变化会清理本城例外、销售记录及失效军团。军团成员索引在编组、解散和归属同步时重建并在加载时核对。每次名单投影只扫描一次本势力在职人员。巡逻与交货的批量索引只在同一只读批次内有效，出航、撤回和推进会使其失效。换旬、外交、路线、仓位、人员或归属改变后重新取数。

## 短期对照

[12 组原始观战数据](observer.jsonl)各跑六旬，每组独立开局，保存后回读核对。72 个旬末样本齐全，未配对 0，存读失败 0。㉑与㉒、㉓与㉔的记录指标在相同输入下逐旬一致。观战时由 AI 接管，不据此推断人类会采用何种授权。

|全图剧本|种子|㉑、㉒期末粮|㉓、㉔期末粮|差额|
|---|---:|---:|---:|---:|
|184 年二月|18402|7,773,577|7,773,578|+1|
|208 年十月|20810|7,955,058|7,955,058|0|
|234 年二月|18402|8,922,364|8,923,348|+984|

㉒曾观测到康居和萨珊的普通文吏出任军备官。㉓、㉔记录均为零。234 年组第五旬差额曾达到 +14,029。城库总和随任命、军队行动与消耗改变，守恒验收采用独立水军账本。三个剧本的结果不外推至全部剧本或长期经济平衡。

### 迭代记录

- 初测目的城易主后的返粮晚了一旬，已将任务核对移至港口入仓之前。最初的普通文吏测试假设开局已有雇员，实际改为在本局雇用候选人。
- 单独调用部分结算阶段后直接读档，因税役尚未完成而被拒。改用正式换旬命令，在可存档边界复核实际调用次数和读档。
- 浏览器初测修正了弹窗定位、异步标签等待与两个无标签选框。进入实际出航时发现确认窗拿不到按需加载的水军航线，改成命令带目的港及给养报价，服务器复核。最终两个语言的确认、撤回和读档均通过。

## 独立复核

[回归](regression.txt) 335 项，[专项与分片](technical.txt) 33 项，[Web 构建与 CI 选择](ci-web.txt) 133 项，前两组重叠 8 项，合计 493 项不同的 Python 用例。后续增加的 3 项和出航报价修正包含在最终专项中。[八组 JS 测试](js.txt) · [29 个剧本目录](campaigns.txt) · [六分片注册表](registry.txt)。分片清单共 249 个模块，本轮只运行相关组。开发分支推送不触发 main 发布流程。

从仓库根目录运行，使用本项目的 Python、Rust 与 Web 运行环境。浏览器脚本写入独立测试存档 `build/navy24/ship.json`，测试时请空出本机 8976 端口。构建目录和执行用时可以不同。验收文件摘要见 [SHA256SUMS](SHA256SUMS)。

```sh
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="source:tests:${PYTHONPATH:-}"
shasum -a 256 -c docs/verification/navy-offices/SHA256SUMS
python3 tools/navy-offices/verify.py
dest=build/recheck-navy
mkdir -p "$dest"
cp docs/verification/navy-offices/plan.json "$dest/"
sh tools/navy-offices/check.sh >"$dest/regression.txt" 2>&1
python3 -m unittest -v test_remake_operations test_remake_ci_shards test_remake_city_revenue >"$dest/technical.txt" 2>&1
python3 -m unittest -v test_remake_web_build test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner >"$dest/ci-web.txt" 2>&1
python3 game/build_campaigns.py --check >"$dest/campaigns.txt"
for i in 1 2 3 4 5 6
do
  python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only
done >"$dest/registry.txt"
python3 tools/navy-offices/probe.py >"$dest/probe.jsonl"
python3 tools/navy-offices/observe.py >"$dest/observer.jsonl"
cmp "$dest/probe.jsonl" docs/verification/navy-offices/probe.jsonl
cmp "$dest/observer.jsonl" docs/verification/navy-offices/observer.jsonl
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
tools/browser-tests/node_modules/.bin/playwright install chromium
python3 tools/navy-offices/fixture.py
python3 game/build_web.py --output "$dest/site"
python3 -m http.server 8976 --bind 127.0.0.1 --directory "$dest/site" >"$dest/server.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
node tools/navy-offices/browser.cjs "$dest/browser"
python3 tools/navy-offices/verify.py "$dest"
```
