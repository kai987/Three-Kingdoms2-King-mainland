# V3.0.9.1 复算与验证

开发基线为 `ce0153cabbafa7fd70a5e1815661181ca96cb89c`。预登记见 [protocol.json](protocol.json)。原档来自 V3.0.8.10 验收分支的 `1dcbc8e2645b458ba02f462e12794f95f01d2220`，V3.0.9 结项记录为 `5cab4db5d2b638113b6e1006189d837ebbe91b26`。原档第 113 旬输入的 SHA-256 为 `de916165b4e3e3a1ba727d2239a82d8706a3a29589fba269cb0082b6a4b9ad5f`。

**观测与判定。** 在正式战略 AI 的紧急、后续和一般调度阶段、真实调兵提交前及南郡对南乡的运输提交后，分别记录当时的已批准军令、三城城仓与保护额、武陵市场库存、买手、命令书和两地报价。一般城市预算取未来三次供餐，按照当前人口和驻军重报价。已确定调走的部队从后续驻军用粮中扣除。城仓可用量单列已经承诺的资源；普通在途粮按保守报价计入，并在同日供餐后入账。南乡除三次供餐外还保留其正式调度已识别的后续需求。仍未发出的报价对收货城的可靠到粮贡献为零。

**同档干预。** 本地采购分别在原账出现合资格买手和真实货源的第 113、115、118 旬进行三次独立回放，每个回放只增加一次采购尝试；保留正常 AI 随后的所有采购。运输比较分别从普通运粮和战略粮仓查询南郡出发的真实路线、物理装载、押运人员、去返程口粮、来源底仓及南乡需求。用原档记录各实体队的出发、交货与归队。诊断期于第 120 旬停止干预，继续查第 121–123 旬重新出现的报价，跟踪供餐和收援至第 128 旬。首次干预前必须匹配同组的领域哈希；没有付费动作时，逐旬世界和随机数必须与同组自然控制一致。

**独立种子。** 每组复用字节相同的开局。全程无观测和只读观测两组须逐旬匹配且期末存档相同。另做一次提前交易的诊断干预，地点按照当旬可见的过去三旬真实增援来源、既有库存、市场报价和可任事人员筛选；第一个可执行的已知缺口后恢复正常 AI。独立组用于观察全局影响，不能替代赤壁同一命令前的配对证据。军事饥损取行军队逐日实扣。按时收援要求原目标城真实接收，分母包含已派但未实收者。押运成本以普通运队逐日真实在队人员数累加。城市购粮金只计正式城市粮食买入交易，全金支出另列全部城仓金借方，包含转出。命令书按正式成功支出回执记录。

**重放。** 在代码分支根目录执行。A 是上面指定提交导出的 `validation/v30810`。O 取新的本地输出目录。安装项目所用的 Rust 工具链与固定浏览器依赖后可按下列命令复算。

```sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
T=tools/economy-balance
O=build/recompute-v3091
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
for lane in official 3089 30810; do
  for spec in normal:113 local:113 local:115 local:118 shipment:113; do
    policy=${spec%:*}
    start=${spec#*:}
    python3 -B "$T/v3091_replay.py" "$A" "$O/paired/$lane-$policy-$start" "$lane" "$policy" --minimum-turn "$start"
  done
done
for index in 0 1; do
  for mode in prepare plain observed advance; do
    python3 -B "$T/v3091_holdouts.py" "$O/holdouts" "$index" "$mode"
  done
done
python3 -B "$T/v3091_results.py" "$O" "$O/summary/data"
```

归档的 `raw` 可直接作为 `v3091_results.py` 的输入，独立生成账表。三个配对原档均通过页面加载，覆盖普通与紧凑两种存档。繁中桌面和日文触屏通过真实控件启动新战役、读旧档并按旬推进，每次都下载、再读回存档。从第 113 旬到第 122 旬的 27 个下载结果与原生回放核对完整领域、随机数、三城的钱粮、武陵市场及曹仁在途与入城状态。默认配置检查 AI 212、同旬双发、30412，以及默认关闭的 3089 与 30810。

```sh
python3 -B "$T/v3091_browser.py" make "$A" "$O/paired" "$O/browser"
npm ci --prefix tools/browser-tests
node tools/browser-tests/transfer-city-rations.mjs "$URL" "$SHA" "$O/browser" "$O/browser-results"
python3 -B "$T/v3091_browser.py" verify "$O/browser" "$O/browser-results"
```

已发布材料包括可直接读取的 `summary/data`、`summary/checks`、原账与两枚独立种子的开局。游戏引擎、经济参数、场景配置和存档格式与开发基线一致。[归档目录](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/codex/frontline-provision-v3091-validation-archives/validation/v3091)
