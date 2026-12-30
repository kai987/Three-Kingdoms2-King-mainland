# 官仓、在途粮和友好贸易交割

新局的农业选项增加⑳、㉑，默认关闭。直接选择 **㉑** 即包含⑳。旧档继续按存档里的规则执行。此轮为技术验收，未取得全剧本长期经济准入。

## 从哪里查看和操作

- 在「軍議 → 貨市」选粮。实存中扣除已承诺和战略封存的部分，保留基本口粮。每批 100 粮。跨势力外售还要满足每月额度、自留量、贸易对象、外交关系和运力限制。
- ⑳将发往本城的商队、普通入城运输队和退回待领的粮计入仓位。**可再收**等于容量减实存、入城在途、退回待领，最低为零。受阻商单已计入在途，不能再加一次。出征补给、已卸货、折返和收货方已经丢失的目的城排除。只有未受阻、仍归约定双方的商单才进入预计收粮时间表。⑳暂留外交即时交割，便于单独比较仓储规则。
- ㉑在「更多 → 外交 → 友好貿易」购买或出售粮食，走货市的实物商路。签约时扣买方货款和运费、卖方库存，登记一张运单，占用货源地运输人手。外交指令只用一张命令书和一次使节行动。宝物、盟友赠粮与本地采购保留原流程。
- 「軍議 → 戰況」和粮食图层显示在途粮及其中商队、待运数。「軍議 → 貨市」可查各段进度和已完成运单。路程日数之外，无护送的多段路线可能还需一旬集结。巡逻豁免沿用现行规则。天气、战事、易主和仓满都可能改变交割日。
- 货到再核对仓位。仓满则整笔等候，易货时双方到齐且可卸粮才交割。等候达到两旬后买方可延期或折返，电脑买方尝试折返。无可用返程时继续等待。未用运费先退给实际垫付城，已支付的护送费不退。返程仓满的整批粮留在待领账，腾出容量后自动补领。
- 货市当前页再按 Enter 保留选项和焦点。同一弹窗切页返回保留方向、货物、数量与排序，清除旧报价、护送和器具选项。换城、换旬或重新打开窗口要重新询价。⑳、㉑的食品外售只列有需求的相邻外城。

## 实际下单

[原版审查](../systems-review/README.md) · [冻结条件](plan.json) · [三组原始交易](contract.jsonl) · [脚本](../../../tools/grain-delivery/contract.py)

234 年二月全图，蜀汉，种子 18402。巴东同旬先从掸国外交购粮，再从货市向同城购粮，各一批。第二笔重查库存、出口额度和运费。下表的余额均在相应指令完成后读取。

|规则与操作|巴东粮|巴东金|掸国粮|掸国金|命令书|在途单|
|---|---:|---:|---:|---:|---:|---:|
|共同开局|41,750|1,380|28,000|680|24|0|
|⑲、⑳ 外交购一批|42,750|1,368|27,000|692|23|0|
|⑲、⑳ 再从货市购一批|42,750|1,327|26,900|692|22|1|
|㉑ 外交购一批|41,750|1,339|27,900|680|23|1|
|㉑ 再从货市购一批|41,750|1,298|27,800|680|22|2|
|㉑ 两单交割后|41,950|1,298|27,800|700|22|0|

㉑两处同一笔报价均为 100 粮、10 金货款、31 金运费、179 天路程，预计第 19 旬交割。下单后实际存读，再隔离执行运输阶段，固定归属、天气和其他收支。第 18 次仍未入仓，第 19 次一起到账，第 20 次未重复入账。实际战役会受沿途条件变化影响。两单合计付 82 金，其中卖方收 20 金，承运账收 62 金。

## 年度对照

[补充样本与字段顺序](focus.json) · [逐旬原始数据](focus.jsonl) · [独立复算](summary.txt) · [开局三旬观战](observer.jsonl)

每个样本按⑲、⑳、㉑各观战 36 旬。起始势力按占一至两城计，小势力存续按期末仍占城计。期末粮只合计有主城池。缺粮统计有主城当旬民食缺口，欠俸统计每旬仍有势力归属的欠俸记录。一笔欠俸跨旬会反复计入，累计数不能当作欠薪人数。

|开局与种子|⑲期末粮|⑳期末粮|㉑期末粮|初始小势力|存续 ⑲／⑳／㉑|累计欠俸记录 ⑲／⑳／㉑|
|---|---:|---:|---:|---:|---|---|
|212 年六月 · 18402|7,117,325|6,931,923|6,931,923|54|29／31／31|0／0／0|
|198 年三月 · 20810|5,753,284|5,753,284|5,753,284|63|31／31／31|120／120／120|
|211 年七月潼关 · 20810|7,238,503|7,250,331|7,250,331|55|29／30／30|0／0／0|

三组日期均配对，九次期末重载一致。另有 184 年二月、208 年十月和 234 年二月各三臂三旬的独立观战与存读。年度样本累计发运 216 单商货，165 单交割、21 单退回、30 单期末在途，包含非粮货物。九局全年没有记录到民食缺口。198 年样本第 24 至 29 旬有欠俸，单旬最多 23 笔。**没有自然触发电脑外交购粮**，⑳和㉑在这些统计上的表现相同。电脑提前采购的截止旬、运费预算只用可控缺粮和报价夹具验证。样本没有证明冬荒、欠俸或兼并速度已经改善。尚需更长周期和更多种子。

## 技术边界

- 运行代码为 [f71d69ee](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/f71d69ee0405291cc3eba328ebbcfc8790b253b5)。开发基线与 Pages 对照写在 plan.json。变更前复核上轮 SHA-256 和 12 项反例，输出逐字节一致。未改变 GIS、底图、道路、仓容公式、税率和自然产量。
- 玩家和观战共用 strategy.settle → industry.tick → merchandise.advance。一旬内第二次调用不得再结算。运单按排队顺序逐笔重读实际仓位。只有交割或退回时才写一次结单。外交好感和贸易收益在交割时记账。
- [库存和报价](../../../source/remake/grain_delivery.py)只在一次读取中复用驻军承诺、主城、在途、劳力、预计抵达和分批报价。下单后及到货、召回、易主、封存、库存、劳力、路线、天气或舰队变化后重新读取。批量调粮仅在互不重叠的买卖城间共用扫描。索引不写入存档。
- [测试](../../../tests/test_remake_grain_delivery.py)覆盖满仓、两单争一位、等待后卸货、封存后旧报价、易主、断交、易货两腿、实际垫资退款、买方付运费、重复结算及旧档。定向修改余额与限制的夹具只用于测试边界。销售、仓满等状态不会强行迁移到旧档。
- 既有测试中运输委任上限断言仍写 99，已补测输入 99 不变、999 收敛到 100，并验证语言切换和提交值。未改动该项运行规则。[回归](suite.txt)中的 237 项含 9 项新增用例，随后[完整专题测试](delivery.txt)覆盖 13 项。[Web 构建测试](webtests.txt)另有 33 项。三份日志去重合计 274 项 Python 测试。另有 [110 项 CI 规则本地测试](ci.txt)、[7 组界面与地图检查](js.txt)、[29 份剧本构建检查](campaigns.txt)。

## 双语实机与复算

[繁中记录](ui/zh-Hant-27.json) · [日文记录](ui/ja-27.json) · [繁中发运后](ui/screens/zh-Hant-27-inbound.jpg) · [日文 320 像素货市](ui/screens/ja-27-quote-320.jpg) · [全部 16 张原图](ui/screens/) · [本地构建](web.json)

新建两个独立 Chromium 会话，宽度 1440、390、320 像素。各语种都从全图蜀汉开局，核对当前页按键、切页还原、三批询价、食品表、外交三批改一批、最终确认及签约后巴东战况。两种语言均显示现粮 41,750、在途 100、其中商队 100。货市和食品页可见选择框无缺名，表格中纯数字无拆行，未记录页面异常。未用真机、读屏器或其他浏览器内核测试。

### 复算方式

从仓库根目录运行。环境为 Python 3.13.16、Node 23.7.0、Playwright 1.64.1。按[项目测试说明](../../testing.md)准备依赖。先用已有记录校验，无需启动游戏。

```sh
shasum -a 256 -c docs/verification/grain-delivery/SHA256SUMS
python3 tools/grain-delivery/verify.py | diff -u docs/verification/grain-delivery/summary.txt -
```

全新采集请使用含本说明及脚本的提交，游戏与测试代码须与 f71d69ee0405291cc3eba328ebbcfc8790b253b5 一致。构建元数据会记录实际提交。下面的构建使用独立输出目录，勿覆盖玩家存档或原始验收资料。

```sh
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="source:tests:${PYTHONPATH:-}"
dest=build/check-delivery
mkdir -p "$dest"
cp docs/verification/grain-delivery/plan.json docs/verification/grain-delivery/focus.json "$dest/"
sh tools/grain-delivery/check.sh
python3 -m unittest -v test_remake_web_build test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
python3 game/build_campaigns.py --check
for i in 1 2 3 4 5 6
do
    python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only
done >"$dest/registry.txt"
for k in contract observe focus
do
    name=$k
    if [ "$k" = observe ]
    then
        name=observer
    fi
    python3 tools/grain-delivery/"$k".py >"$dest/$name.jsonl"
    cmp docs/verification/grain-delivery/"$name".jsonl "$dest/$name.jsonl"
done
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
tools/browser-tests/node_modules/.bin/playwright install chromium
python3 game/build_web.py --output "$dest/site"
python3 -m http.server 8976 --bind 127.0.0.1 --directory "$dest/site" >"$dest/server.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
node tools/grain-delivery/browser.cjs "$dest/ui"
python3 tools/grain-delivery/verify.py "$dest" >"$dest/summary.txt"
diff -u docs/verification/grain-delivery/summary.txt "$dest/summary.txt"
```

### 失败记录和适用范围

- 第一次年度采集直接读取尚未发生欠俸时不存在的 payroll 字段，九组均在首旬停止。[未配对原始记录](focus-stop.jsonl)保留在此。按既有年度采集逻辑将缺省欠俸账本计为零，重跑所有九组，未混用失败样本。最后一次完整对照没有缺失日期。
- 初次专题测试先导入动态外交模块，引发循环依赖。改为先载入外交入口。命令确认的测试夹具还缺外交命令书价格，已补明一张。首次枚举测试用了单分片，项目要求六分片，已按规定全部重新枚举。[登记清单](registry.txt)含 248 份 Python 测试文件，各一次。枚举不等于全量执行。CI 门禁的篡改样本按预期输出一次校验失败，测试本身通过。
- 早期浏览器检查依次遇到了「更多」未展开、货币文本由本地化引擎改写、尚待二次确认、异步载入军议未完成和日文「糧」规范化的问题。在二次确认中发现漏报运费，已修改游戏。脚本现按真实操作打开菜单、核对总额、确认命令、等待军议和验证入账状态。最终结果以重新构建的完整 Web 包为准。
- 本轮没有处理水军实载和巡逻资格、子女任职、全局导航或委任规则，也没有修改历史脚本和原版验收基线。没有创建 PR、合并或部署。
