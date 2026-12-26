# 地理資料分層

地圖修改請遵循[地圖開發與驗收規則](../docs/map-development.md)，包含河海連通、全圖港標尺寸、岸線位置及跨季實裝檢查。

[physical-v1 原始資料清單](baselines/physical-v1/sources.tsv)按首次勘察及後續擴圖留下的來源校驗值封存。它是專案現有外部資料的第一個統一版本。各資料源的精度、年代及涵蓋範圍不同，現代地貌不能直接當作公元 208 年的實測地圖。

| 層次 | 內容 | 更新方式 |
|---|---|---|
| 原始地理 | 高程瓦片、陸地海岸、湖泊、河線、河網、河寬、生態區原檔 | v1 只讀，新增資料另立版本。保留 v1 清單與原檔 |
| 歷史考證 | 古河道、古海岸、史料、年代、可信度 | 按年代保留獨立推定，記錄與原始資料的差異 |
| 遊戲與繪製 | 城址、道路、港津、通航、過水、可玩水面、植被與底圖 | 在工作副本上計算。不得反寫原始層或把遊戲圖當作自然地理底本 |

## 已封存的資料

目前的[分期區界與河海口門](../docs/verification/map-556/README.md)由 5.54 水面和底庫衍生。按開局年月連接 `district_index` 與 `district_shapes` 的 `version`。航線依 `lane_media.section` 和 `part` 還原順序，`media` 是所在水面，`access` 是原通行類型。切換勢力只改擁有者，勿反寫城界或原始地理。

- 4.10 的 D2-2 區域有 29 幅 [Copernicus GLO-30](https://copernicus-dem-30m.s3.amazonaws.com/readme.html) 地表模型。[原始說明](../docs/verification/map-410/README.md)記載的海上缺幅照原狀保留。
- 4.26 和 5.07 共 2,856 幅 [Terrarium](https://registry.opendata.aws/terrain-tiles/) 瓦片，保留原始層級 8 與 6。全域概覽取資料範圍東經 60 至 144 度、南緯 10 度至北緯 60 度。這些來源的取樣解析度與遊戲繪製時的每單位 16 像素分開記錄。
- 兩種比例尺的 [Natural Earth](https://www.naturalearthdata.com/downloads/) 陸地、湖泊、水系共 6 包。[HydroRIVERS 1.0](https://www.hydrosheds.org/products/hydrorivers) 亞洲、西伯利亞、歐洲、大洋洲 4 包。[GRWL](https://zenodo.org/records/1297434) 現代河寬與 [RESOLVE 2017](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017) 生態區各 1 包。來源說明見 [4.22](../docs/verification/map-422/README.md) 和 [5.48](../docs/verification/map-548/README.md)。
- 共 2,897 個原始物件。三份相同資料曾被兩個工作路徑各自引用，因此恢復後共 2,900 個檔案。遊戲地圖、歷史推定、人物資料、行軍路網、人工修過的岸線均不納入。額外的[高程快取摘要](baselines/physical-v1/elevation-cache.sha256)只用於檢查繪圖輸入。

## 驗證與恢復

在專案根目錄使用 Python 3.13。macOS 原檔保存在 `~/Library/Application Support/Three-Kingdoms2-King-mainland/gis/physical-v1.zip`，其他系統預設使用 XDG 資料目錄。該檔案在工作樹之外，沒有加入 Git。遠端保留每個原檔的雜湊、來源 URL、快取映射及還原工具。在其他電腦使用時可先複製此唯讀歸檔，或以相同原檔重建。僅有 Git 清單時，若上游撤檔或換檔且沒有原檔副本，工具將停止。

```sh
python3 -B tools/gis/catalog.py
python3 -B tools/gis/physical.py verify
python3 -B tools/gis/physical.py restore
```

- `catalog.py` 從舊版勘察記錄獨立重算清單，並檢查固定摘要。這一步不需要本地大檔案。
- `seal` 僅在歸檔不存在時從快取建立，逐件驗證後才發布唯讀檔案。再次執行只驗證。若本機沒有原始資料，`seal --fetch` 可逐件取回缺檔，內容必須與封版時完全相同。
- `verify` 檢查歸檔成員、權限和所有原始位元組。遊戲運行不需要讀取歸檔。
- `restore` 只補遺失的工作檔，若已有不同內容則拒絕覆寫。還原的工作副本彼此獨立。解包生態區與重建高程快取仍沿用各版資料處理程序。
- [5.48 全圖繪製入口](../tools/map-548/replay.sh)在起始及安裝前驗證封版清單、繪圖使用的原始資料和高程快取。本機已有歸檔時同時逐件驗證。若缺少 HydroRIVERS 壓縮檔，原有流程仍可按固定摘要下載，安裝前必須全部匹配。單獨執行歷史腳本不等於執行這兩項檢查。

[本版驗收、實驗與限制](../docs/verification/map-551/README.md)
