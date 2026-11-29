# 独立复算

在 V3054 验收分支，从仓库根目录用 Python 3.11 或更新版本运行以下命令。父提交已经保存固定的 V305、V3051、V3052、V3053 归档和成员清单。

```sh
archive=validation/v3054
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
python3 -B "$archive/summary/sources/v3054_recompute.py" "$archive"
PYTHONPATH="validation/v3053/summary/sources" \
  python3 -B -m unittest discover -s "$archive/summary/sources" -p test_v3054_journeys.py -v
```

复算校验原 ZIP 和逐个成员，按原相对路径安全解包，重建六条流水的旅程身份，再由独立等价类校验器检查全部五组配对。它还比较未改动的八份身份周边输出，复核真实切片、四笔城市缺额、每笔冬季军粮收据及五层 45 局矩阵。无需启动游戏或访问私人目录。

查看中间结果可加 `--output` 指定一个尚不存在的本地目录。所有原始游戏日志仍由原归档提交保存一次，修订目录存的是本轮派生表。

[输入及执行身份](../checks/sources-and-input-map.json) · [完整复算记录](../checks/independent-recompute.json)
