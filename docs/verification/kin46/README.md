# 全勢力婚配與手足生母

[驗收計畫](plan.json)記錄對照版本、兩份官渡存檔的雜湊和通過條件。原始存檔及截圖只留在本機。此版改動軍議、家譜的顯示和送單來源，沒有更動回合、婚配資格、史料、存檔格式或婚後歸屬。

## 同一窗口辦理

軍議的「人事委任 → 家族」顯示各城合資格人選，預設優先列出開窗城池。搜尋和排序只處理當前候選資料，按姓名、所在地、性別、歲數、統武知政魅對照，對象欄另列親善。選定方式、名分或我方人選後重算對象。外交婚及收編仍受宗室等限制。招親清空第二人，名單無匹配時不可送單。

- 婚配以第一人所在城為命令來源。外交婚報價、交割、招親及金錢檢查均跟隨該城。原有下令函式在提交時再次驗證。取消返回原窗口。
- 和離、休妻、遣妾、扶正及解除外交聯姻沿用家族記錄，另選支出城。拜訪、贈寶、結義與收徒可換城辦理，需該城有兩位可行動者。
- 沿用每版軍情投影。索引與本城優先順序只在該次軍議內複用，狀態修訂、易主、調任、婚姻或出勤變更後舊畫面不能再發單。新畫面依最新修訂重建。家譜分本局與史實，手足使用各自的親生母親記錄，未知者各自標示，不合併為同母。

## 成對覆核

[改動前](before.jsonl)與[改動後](after.jsonl)各含桌面日文和窄屏繁中兩組。兩組均完成，無未配對樣本。實際下令只在改動後的獨立測試程序進行。

| 測項 | 對照 | 本版 |
| --- | --- | --- |
| 第 237 旬由沛開窗，正婚我方人選 | 6，無下邳關羽 | 15，含關羽，15 列均可直接比較 |
| 第 159 旬由劉備點入劉德英 | 9 位手足，無母系分組 | 糜氏 5、甘氏 4，均可定位並切入母親家譜 |
| 第 159 旬由敦煌選安定與漢陽人選 | 開窗城池無發起人 | 27 名合資格發起人，取消無變更，確認後安定減 40 金、命令書減 1，其他城金錢不變 |

另驗證下邳 69 金無法負擔 100 金聯姻費，切城後人際往來只列當地人員。解除聯姻為零金，無現金仍可辦理。瀏覽器驗收中修正了測試對古地名、零費用操作和魅力值的假設，按本局城名、操作報價及原始能力值復核。首次檢視時母系標題的內嵌定位未生效，已改由畫布排版時設定座標，並加入標題實際位於可視區的檢查。

## 復算

在專案根目錄依 [測試環境](../../testing.md) 安裝依賴及 Chromium。以計畫所列雜湊辨識兩份私有輸入，設定環境變數 SAVE159 和 SAVE237 指向副本。用獨立伺服器執行，請勿在玩家程序測試下令。對照由另一工作樹的計畫基線啟動同一命令，使用本版腳本把 after 改為 before。

```sh
mkdir -p build/kin46
python3 -I -S -B game/serve.py --port 18947
```

另開終端機執行以下檢查。詳細結果見 [瀏覽器](after.jsonl)、[戰役](python.txt)、[前端](javascript.txt)及[語系與史料](locales.txt)。

```sh
set -eu
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
node tools/kin46/ui.cjs "$SAVE159" "$SAVE237" after 18947
node tools/kin44/sun-ui.cjs "$SAVE237" 18947
node tools/kin44/ui.cjs "$SAVE159" kin46 18947
python3 -m unittest -v test_remake_households test_remake_lineage test_remake_officer_bonds test_remake_family_changes test_remake_strategy
for file in tests/test_remake_*.cjs; do echo "RUN $file"; node "$file"; done
python3 game/build_message_locales.py
python3 game/build_locales.py
for file in audit ruler_audit retainer_audit; do python3 "tools/scenario-history/$file.py" --check; done
shasum -a 256 -c docs/verification/kin46/SHA256SUMS
```
