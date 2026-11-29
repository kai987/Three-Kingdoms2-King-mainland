# 从签名原账复算

检出当前验收分支，然后从仓库根目录运行以下命令。脚本使用 Python 标准库。复算读取 ZIP 成员、指纹、真实仓库存取、城市与单位逐餐以及已提交状态。

```sh
archive=validation/v3052
scripts="$archive/summary/sources"
raw="$(mktemp -d /tmp/tk2-v3052-recompute.XXXXXX)"
python3 -B "$scripts/v3052_packages.py" verify "$archive" --extract "$raw"
python3 -B "$scripts/v3052_packages.py" historical validation/v305 --extract "$raw/references/v305"
python3 -B "$scripts/v3052_packages.py" historical validation/v3051 --extract "$raw/references/v3051"
python3 -B "$scripts/v3052_lifecycle.py" "$raw/supplement" "$raw/recomputed/lifecycle-original" \
  --original validation/v3051/summary/data/matrix/road-demand-endpoints.csv \
  --reference "$raw/references/v3051/raw/matrix"
python3 -B "$scripts/v3052_lifecycle.py" "$raw/matrix" "$raw/recomputed/lifecycle-candidate"
python3 -B "$scripts/v3052_economics.py" history --root "$raw" --output "$raw/recomputed/matrix"
python3 -B "$scripts/v3052_economics.py" matrix --root "$raw" --output "$raw/recomputed/matrix"
python3 -B "$scripts/v3052_chibi_chain.py" "$raw" "$raw/recomputed/matrix"
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
```

比对 `recomputed` 与 `summary/data` 中对应的逐场、告警、出征归属、道路终局和账桥。固定实扣复算另使用 V3043 的 `52b3bce52c987ff2bbd91b87d5965ed3ed498e3c` 输入归档。新臂源在 `fixed/`，原稳定固定臂沿用旧 V3051 包内 `raw/fixed/B0-*`。将两者并在同一读取目录，以成员 `identity.json` 组成 `completed.json` 数组，再运行 `v305_fixed.py`，由旧签名清单校验空间粮流及到达前占位输入。运行配置与来源索引在 [来源清单](../checks/sources-and-input-map.json)。

正式引擎 SHA 由 [协议及采集运行清单](../checks/simulation-manifest.json) 记录。开发分支在 `tools/economy-balance/v3052_probe.py` 及 `v3052_run.py` 提供普通命令采集工具。原运行 ZIP 保留完整实际身份和每份成员 SHA-256。
