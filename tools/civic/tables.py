"""Make the scenario ledger readable without running the game or opening a spreadsheet."""

import csv
from pathlib import Path


def render(folder: Path):
    def index(name):
        with (folder / (name + "-runs.csv")).open() as stream:
            return {(r["case"], r["seed"], r["arm"]): r for r in csv.DictReader(stream)}

    def pct(row):
        return "{:.3f}%".format(100 * int(row["unpaid"]) / int(row["persons"]))

    lines = [
        "# 逐劇本對照",
        "",
        "[驗收摘要](README.md) · [復算口徑](method.md) · [五年原表](observer-runs.csv) · [三十年原表](panel-runs.csv)",
        "",
        "每行為一個劇本和種子。對照為原版，首輪為加入押運、借餉、安置、人際及兵變，追加組再開放欠俸後賣寶。欠俸率按人月計算。金、糧缺口為全局各月加總，依次列出對照、首輪、追加組。近似數值可能因顯示位數而相同。",
        "",
        "## 五年戰略觀戰",
        "",
        "| 劇本 | 種子 | 對照欠俸 | 首輪欠俸 | 追加欠俸 | 欠金 | 欠糧 | 救急賣寶 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in ("observer", "panel"):
        if mode == "panel":
            lines.extend(
                [
                    "",
                    "## 三十年固定城域",
                    "",
                    "本組沒有押運階段。追加組與首輪的逐月原始記錄須一致。出生、單城峰值及最多待補人數依次列出對照、首輪。",
                    "",
                    "| 劇本 | 種子 | 對照欠俸 | 首輪欠俸 | 出生 | 單城峰值 | 最多待補 |",
                    "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
                ]
            )
        data = index(mode)
        for case, seed, arm in data:
            if arm != "base":
                continue
            base, first, last = group = [data[case, seed, k] for k in ("base", "civic", "relief")]

            def series(key):
                return " / ".join(r[key] for r in group)

            cells = [case, seed, pct(base), pct(first)]
            if mode == "observer":
                cells.extend([pct(last), series("goldGap"), series("grainGap"), last["emergencySales"]])
            else:
                assert all(first[k] == last[k] for k in first if k != "arm")
                group = group[:2]
                cells.extend(series(k) for k in ("births", "peak", "maxWaiting"))
            lines.append("| " + " | ".join(cells) + " |")
    (folder / "cases.md").write_text("\n".join(lines) + "\n")
