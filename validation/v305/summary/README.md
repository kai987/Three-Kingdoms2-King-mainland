# V3.0.5 驗收資料

- [驗收報告](docs/v305-review.md)
- [規則、介面與重放](docs/rules.md)
- [五個 24 個月配對條件](data/matrix/scenario-scores.csv)
- [三個歷史原檔窗口](data/history/windows.csv)
- [性能報告](docs/performance.md)
- [階段判定](checks/stage-status.json)
- [來源、配置與分包清單](checks/simulation-manifest.json)
- [GitHub CI](checks/github-ci.json)
- [SHA-256 清單](../SHA256SUMS.txt)

把三個矩陣 ZIP 解至同一個空目錄，保留 `raw/matrix/` 路徑。以 Python 3.11 或更新版本執行以下命令，從解出的原帳重建 CSV。固定樣本、歷史回放、受控案例、預檢及性能各有獨立分包。每個 ZIP 皆附逐檔雜湊，原檔的路徑和來源在協議、檢查清單及各局清單記錄。

```sh
python3 -B summary/sources/v305_verify.py /path/to/extracted/raw/matrix summary/checks/protocol.json /path/to/recomputed
shasum -a 256 -c SHA256SUMS.txt
```
