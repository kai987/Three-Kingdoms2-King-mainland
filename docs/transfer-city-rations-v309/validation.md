# 原始输入、重算与发布核验

使用 docs/transfer-city-rations-v309/protocol.json 中预登记的基准、两枚独立种子和准入条件。游戏运行使用正式的 observe_turn 入口。固定组读取 V3.0.8.10 归档提交 `1dcbc8e2645b458ba02f462e12794f95f01d2220` 的输入，逐文件核对 SHA-256。第 113–119 旬按原流水逐项核对世界哈希和随机数，并与第 120 旬前的真实存档比对。三组的战局差异始于既有海运规则，各干预臂均与本组原支出前的世界哈希和随机数配对。

**诊断分支。** normal 正常执行。other 在同一目标、对手和人员约束下检查所有其他自有城市，有合法方案时才调用正式集结入口，无方案则回退原命令。delay 暂缓该城当旬这次前线集结，下旬让战略 AI 重评。delay-same 额外要求原班武将仍能合法调动，重新报价后只发这一班。未预留人员，未把未来运输或未发生的结算加入库存。晚到天数均相对正常方案最初报价的第 122 旬，非相对延期动作自己的新报价。逐组结果见 wuling-comparison.csv。

**独立组。** 预登记的两枚种子每个运行三种已有规则配置。城市欠粮直接取扣粮事件；军队饥损只统计行军军队的日结算，运队不计入。新发援军在 AI 的前线集结、邻城增援或战略增援决策上标记，实际入目的城才算收援。原定时限取该单位出发时经天气修正的报价。没有原目的地回执的单位分别记入已到期未收和未到期。总攻势看真实进攻命令与战斗数。结果文件保留各比率的分子、分母及仍开放的任务。

额外在两枚种子的正式默认配置上做 normal、other、delay 三臂。先用当时已知的库存、实际装粮、调走/留驻人数与本期可预计的收入筛查集结调兵。只对第一次符合条件的暂缓做一次干预，此后照常运行。改来源要求等量或更多的兵及武将、预计到达不晚、来源的下一餐足额，不加大原决策对暴露前线的风险。记录比对的是当时可发的实际游戏报价。没有合格来源时，终局存档和逐旬随机数须与原路径一致。延后后原军若没有再出发，仍保留原任务的未收到与实际其他编组。

**本地复算。** 在本版源码目录选择新的输出路径。A10 指向上面指定归档的 validation/v30810，R 指向本版验收分支中的 validation/v309/raw。

```sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
T=tools/economy-balance
O=build/recompute-v309
mkdir -p "$O"
for lane in official 3089 30810; do
  for policy in normal other delay delay-same; do
    python3 -B "$T/v309_replay.py" "$A10" "$O/fixed/$lane-$policy" "$lane" "$policy"
  done
  for index in 0 1; do
    python3 -B "$T/v309_observe.py" "$O/natural" "$index" "$lane"
    python3 -B "$T/v309_observe.py" "$O/natural" "$index" "$lane" --plain
  done
done
for case in 208-10-930901 227-02-930902; do
  for policy in normal other delay; do
    python3 -B "$T/v309_screen.py" "$O/natural/$case/official" "$O/screen/$case/$policy" "$policy"
  done
done
python3 -B "$T/v309_results.py" "$O" "$O/recomputed"
python3 -B "$T/v309_results.py" "$R" "$O/from-archive"
```

**读档与实际浏览器。** 通过页面读取普通和紧凑存档、单旬推进、下载、再载入，检查完整领域哈希、随机数、武陵库存、第 337 / 339 队粮袋和零陵名册的接收时点。延期分支由独立复放产生，浏览器从已经合法发运的在途存档接着运行。繁中桌面、日文触屏各从一次真正的新战役读取默认配置。普通 JSON 样本保留游戏导出的键顺序。两端使用同一份写入磁盘的输入，逐旬对比完整状态、随机数及原固定回放。首次上线复验中，两份样本曾被验收工具按键名排序。三次推进的差异都限于内政报告列表；本地引擎读取相同排序文件时，完整状态与当时公开版逐项一致。原失败记录保留在验收归档。已有旧版行军和跨后端存档另由项目的兼容回归覆盖。URL 与 SHA 对应同一实际构建。

```sh
npm ci --prefix tools/browser-tests
python3 -B "$T/v309_browser.py" make "$O/fixed" "$O/browser"
node tools/browser-tests/transfer-city-rations.mjs "$URL" "$SHA" "$O/browser" "$O/browser-results"
python3 -B "$T/v309_browser.py" verify "$O/browser" "$O/browser-results"
```

归档内的 summary/data 提供可直接读取的 CSV。summary/checks 记录基线、地图及剧本哈希、源码与验证版本、CI、部署和线上行为。SHA256SUMS 覆盖公开验收数据；原输入可按已固定的 V3.0.8.10 提交单独取得。
