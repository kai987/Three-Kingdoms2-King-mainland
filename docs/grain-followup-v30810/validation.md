# 复放与独立重算

预登记文件为本目录的 protocol.json。开发基准为 f295a767ac7b367b8f44a8933a38f6d04bbdcf02，候选机制冻结在 532f62bb。V3089 验收资料取自 d331090d9bb1406960457021026e631f2efcf29c，玄菟的初始检查点取自 V3088 归档 a16ab43fbd1c73d9871443ef8d717587ec050436。所有输入均为公开、可复现的游戏观战存档。

在仓库根目录执行下列命令。A9 和 A8 分别指向前述 Git 提交中的 validation/v3089 和 validation/v3088。R 指向本版验收分支中的 validation/v30810/raw，O 是新的工作目录。需要仓库规定的 Python、Rust 及游戏数据。

```sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
T=tools/economy-balance
O=build/recompute-v30810
mkdir -p "$O"
cp "$A9/raw/paired/candidate/227-02-890901/overlaps.json" "$O/previous-overlaps.json"
for lane in release candidate; do
  python3 -B "$T/v30810_checkpoints.py" "$A9" "$O/checkpoints" 208-10-890902 "$lane"
done
python3 -B "$T/v30810_checkpoints.py" "$A9" "$O/checkpoints" 227-02-890901 candidate
for id in 0 210 231 264 265 338 373 394 452 261; do
  python3 -B "$T/v30810_cases.py" "$A9" "$A8" "$O" "$id"
done
for arm in original candidate; do
  python3 -B "$T/v3089_fixed.py" "$A8" "$O/xuantu-$arm.json" "$arm"
  cmp "$O/xuantu-$arm.json" "$A9/raw/fixed/$arm.json"
done
for index in 0 1; do
  for lane in official monsoon followup; do
    python3 -B "$T/v30810_holdouts.py" "$O/holdouts" "$index" "$lane"
  done
done
for case in 208-10-891001 227-02-891002; do
  python3 -B "$T/v30810_choices.py" "$O/holdouts/paired/followup/$case" "$O/choices/$case"
  for lane in official monsoon; do
    python3 -B "$T/v3089_books.py" "$O/holdouts/paired/$lane/$case" "$O/final-books/$lane/$case"
  done
done
python3 -B "$T/v30810_results.py" "$O" "$O/recomputed"
python3 -B "$T/v30810_results.py" "$R" "$O/from-archive"
```

**固定实验。** 控制、等待、改买和改道从同一个决策前存档恢复。同旬等待分支暂缓该目标余下的实体送粮，其他真实决策照常进行。改买分支仅能使用当次真实报价中的合资格买方；六笔重复发运均无可付本地报价。route 只替换一次，有可核实替代的扶风再运行正式 followup。出师表每笔运行至最后一期账单，扶风推进到第 131 旬，覆盖两种押运方案的实际归队。历史案例使用正常游戏时间，没有取消已经在途的运队、免费补粮或把入仓提前到供餐之前。

fixed-costs.csv 中城内未付是该目标城市的实际扣账，all_unpaid 和 escort_rations 覆盖窗口内的全地图。目标运队的押运实耗和人日另列；结案为空表示窗口内尚未结案。不同短窗口存在重叠。独立观战按城旬统计欠粮，用实际应付、实付、缺口及运队的真实扣粮和押运人日复核。每笔经济相关命令书按真实扣账匹配，每旬重算完整世界和随机数，并核对期末存档。初始状态只允许两个登记的实验开关存在差异。

**浏览器。** 使用仓库固定版本的 Playwright。先生成输入，再通过普通加载、单旬推进、下载和重新载入，与同一输入的原生引擎对照。URL 为本地构建或公开版的实际项目路径，SHA 对应该构建提交。

```sh
python3 -B "$T/v30810_browser.py" "$O" "$A9" "$O/browser-inputs"
S="$O/browser-inputs"
node tools/browser-tests/convoy-closure.mjs "$URL" "$SHA" "$S" "$O/browser-results" "$S/samples.json"
python3 -B "$T/v3088_fixed.py" browser "$S" "$O/browser-results"
node tools/browser-tests/monsoon-cargo.mjs "$URL" "$SHA" "$A9/raw/fixtures" "$O/quotes" followup
```

归档的 SHA256SUMS、分支指向和线上复验信息见 summary/checks。生产版本取自实际网页的运行包与构建标识。
