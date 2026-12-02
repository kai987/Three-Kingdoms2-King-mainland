# V3.0.8.5 长期战役与真实浏览器换旬

本轮从四个剧本的官方新战役开始观战。难度为普通，寿命按史实，AI 使用 212、运输同旬可双发、调度 30412、河埠 3043。3075 人员预留与 3083 调粮延期关闭。实际开局由检查过的共享配置生成，每局有独立的剧本哈希、种子及原始开局存档。[固定方案](protocol.json) · [开局配置](../personnel-competition-v3075/opening.json)

## 观战与复核

- 黄巾、官渡、赤壁、出师表各用 850501、850502 两个种子运行 180 旬。在五年期末，按未结普通运队已占用的旬数之和挑选第一局，再从余下战役中选出观测版原生引擎换旬 CPU P95 最高的一局。该 CPU 数据包含收据观察器的工作量。
- 对所选战役从开局连续运行至 720 旬，同时从原五年存档另起进程运行相同后缀。每旬核对全领域哈希、随机数、逐餐结算、运输收据、押运员及粮食承诺。另从开局用优化后的引擎复放所有五年及二十年样本，逐旬核对原有结果。战役如提前结束，记实际结束旬和原因。
- 缺粮计当次实际应付与实付之差。一城在一旬内有实际缺口计一城旬。行军和运队的饥损分别使用各自日结算记录。原地等待至少 18 旬的运队另列原因、人员、交付或期末状态。这个阈值只用于筛选调查对象。
- 检查点核查实际生效的行军节点预留、粮仓尚未发运的承诺和押运员归队冷却。报表保留被占城市的原势力、当前势力、收容条件、库存及运队实际持有的资源。

## 浏览器测量

在同一台机器用正式静态页面加载真实 JSON 文件，选择即时观战，按正式单旬指令推进，等待渲染及当次年度保存完成。每个输入重复五次，分别覆盖普通旬、月末及跨年。每次跨年均检查恢复点已写入，下载 JSON 后从文件控件重新读入并验证完整状态校验值。分别记录推进、导入和导出的墙钟时间及字节数。P50、P95 按最近秩计算，每格五次时 P95 为该格最大值。函数分析使用单独的原生复放。

## 复算

在开发分支创建工作目录，将验收归档的 `validation/v3085/raw/` 内容放入 `build/v3085/`，以下命令可从原账重新导出统计表。

~~~sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust RUSTUP_TOOLCHAIN=1.93.0
python3 -B game/build_march_core.py --check
python3 -B tools/economy-balance/v3085_results.py build/v3085 build/v3085/recomputed
python3 -B tools/economy-balance/v3085_review.py build/v3085 build/v3085/recomputed
~~~

复跑自然战役时，设置 `TK2_OBSERVER_RUNTIME_ROOT` 为相应引擎提交的独立工作树，在该树先构建原生后端，使用本版工具执行以下命令。输出目录必须全新。将 `--cases` 设为筛选结果中的 `剧本:种子`，传 `--turns 720` 可从开局连续运行，另传 `--resume 五年输出目录` 会载入对应战役的 180 旬真实存档。

~~~sh
python3 -B tools/economy-balance/v3085_campaign.py build/replay/screen --workers 4
python3 -B tools/economy-balance/v3085_results.py build/replay build/replay/tables
~~~

浏览器使用 `tools/browser-tests/long-campaign.mjs`，参数依次为本地游戏 URL、检查点清单和新 JSONL 输出路径。清单内的文件路径相对于启动目录。核对单旬热点可运行 `v3085_profile.py 战役目录 旬序号 输出.json`，它会验证被分析的那一旬与自然运行的完整状态一致。

[查看验收结果](results.md) · [逐城逐月统计、回放存档及校验清单](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/codex/long-campaign-v3085-validation-archives/validation/v3085)
