# Disaster 1.6 與 Map 1.4

在 190 年 1 月劇本的「實驗規則」選 **Disaster 1.6**。預設仍關閉。規則版本 7 延用 1.5 地震帶、餘震、堰塞湖、海嘯、災損及重建。新參數是本作玩法設計，不能用來預測真實傷亡。既有存檔不自動升級。各版本都修正了到達時遇上新斷路而無法進入戰鬥的問題。

## 在途、戰場與救援

- 換旬先走完上一旬的逐日移動及糧秣，再於 `road_disasters.settle` 處理新災情。每旬由 `settled_turn` 守門，玩家和觀戰共用。抵達終點的隊伍交給抵達流程，不再收取途中震損。驗證既有戰鬥時可核實原連線，仍檢查日期、方向及可用路線，新出發不能穿越封路。
- 依實際工作量定位有方向的路段，精確到萬分之一。實體道路以分段權重換算位置，斷點以該段中點前後各 10% 為範圍。已超過範圍可前進，斷點前或範圍內會停下，尚未進入下一段則在節點等候。水路沿用封港或堰塞湖時限。等待時每日耗糧，斷糧規則仍有效。
- 在陸路途中以兩端座標插值，使用當旬地震方向與衰減，取最高局部烈度一次。Ⅵ、Ⅶ、Ⅷ、Ⅸ 以上分別減 1%、3%、6%、10%。山地、關隘、山谷另加 2 個百分點；恰逢該段新崩塌，採所在地與崩塌烈度的較大值，再加 5 個百分點。各隊武將部下減員向上取整，有兵者保留至少一人。運輸貨金、糧及預備兵按同率扣減，寶物不扣。回執隨旅程入檔，讀檔重算位置、震源與損失。
- 每隊每旬一次處置。待援沿用自動等待；不下令也不會越過阻斷。搶修須由受阻路段端點的己方城池出 120 金、1 本命令書，對所有使用這段路的隊伍即刻生效，不能補回已等候的天數。重疊路段一次只修一個實體斷點，新震可以再度截斷。不能用搶修解除水路封鎖。電腦在命令書重置後，對當前路段尚餘至少兩旬、端點有 240 金及命令書的受困隊伍，每勢力每旬最多搶修一次，否則沿用等待及補給規則。
- 一般調動部隊及運輸隊走到實際節點，有合法路徑時才可繞行或撤回原城。續程沿用原有行軍與運輸容量、糧袋、歷史及送達流程。不可在半途瞬移或改派已有專項接濟、託運與回程任務的隊伍。
- 戰鬥不推進戰略日期。當旬受震城池的野戰按開戰日與戰鬥編號各結算一次，雙方損失率為烈度減五個百分點，最低為零。火災或延燒加 2 點，烈度至少 Ⅶ 且城牆損傷達 5 時守軍再加 2 點。強主震第二個戰鬥日模擬一次低一級的局部餘震，戰略餘震不再派生一次。只扣戰場現存兵，戰後沿用既有結算。空城不觸發雙方戰損。
- 橙旗及青色搶修線均為示意，清單可查看當前路段、剩餘旬數與可選路徑。地圖不另建救援隊。玩家只可處理己方隊伍。以實際入城人口寫入本旬遷徙，歷史模式切換成累計值，不疊加兩次。受災記錄與命令在換旬時清空，搶修記錄保留到原封路到期。
- 批次共用震源投影及斷路索引。實體路段權重只讀，修復、失效、新震以路段與截止旬變動使索引失效，水道另取當前狀態。每天按當日工作量決定是否可走。每次命令重查所有權、餘額、命令書、路線、容量及位置，地圖不另做結算。

## 重現與對照

凍結基準為 Map 1.3 `dc83e7dbdf36dc7d485c6d79663d33a82798751d`，核對時遠端 main 為 `75a71c3d6824f242947984ba375175c7d595620a`。驗收條件為既有 4,107 行輸出逐位元組一致、軍隊與運輸隊八個處置分支全部結束、重複命令不二次扣款、正常存檔可重載、篡改旅程被拒，桌面與觸控瀏覽器均能完成處置。只比較此劇本固定輸入，不外推全劇本的平衡。

```sh
python3 -B tools/check_disaster_15.py > /tmp/disaster15.jsonl
python3 -B tools/check_disaster_16.py --example /tmp/map14.json > /tmp/disaster16.jsonl
shasum -a 256 /tmp/disaster15.jsonl /tmp/disaster16.jsonl
```

範例檔以獨佔方式建立，重跑請換一個空檔名或略去 `--example`。在遊戲「讀取進度」載入即可於第 16 旬選擇應變。此為測試局，以既有結算入口推進，不執行各勢力完整 AI。只有扶風抵達案例以正常回合指令推進電腦。

| 固定場景 | 實測結果 |
| --- | --- |
| 1231、董卓、扶風往漢中 | 原版本第 4 旬抵達被拒。修正後規則 6、7 均能開戰、重載 |
| 32853、劉焉、漢中往梓潼 | 規則 6 與 7 的第 14 旬同路段。722 人對 700 人，運輸貨金 100 對 97、糧 814 對 789 |
| 116863、成都往朱提 | 第 13、14、15 旬出發，第 16 旬分別為已通過、正在山崩範圍、未進入路段。減員 74、318、0 |
| 116863、犍為受阻 | 搶修第 20 旬抵達，待援及繞行第 23 旬抵達，撤回第 17 旬返抵成都。運輸分別送糧 579、579、432、0，正常交付後護送人員分別於第 23、26、26 旬返回 |
| 116863、流民 | 第 19 旬江陽至巴郡 500 人、南廣至犍為 400 人。第 20 旬江陽再遷 300 人 |
| 24670、安定對京兆 | 使用戰鬥初始化入口。首日地震、火災及城牆坍塌，攻守各減 129、2,083；次日餘震各減 31、330。撤退後只結算一次 |

## 驗收命令與雜湊

```sh
env PYTHONPATH=source:tests:tools nice -n 10 python3 -B -m unittest test_remake_seismic_damage test_remake_aftershocks test_remake_quake_losses test_remake_seismic_recovery test_remake_road_disasters test_remake_march_supply test_remake_view_transport test_remake_battle_supply test_remake_logistics test_remake_ci_scope.ScopePlanTests.test_map_disaster_projection_selects_route_recovery_and_save_checks
( for f in events dialogue facilities browser_scope order_confirm map_actions map_navigation map_disasters map_render_cache map_bridges map_terrain economy_supply_events view_cache save_transfer i18n_runtime battle_view command_books march_supply; do node tests/test_remake_$f.cjs || exit 1; done )
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Map 1\.[234]|Disaster 1\.[456]|map mouse/touch' --reporter=list
```

| 檔案或輸出 | SHA-256 |
| --- | --- |
| `game/data/campaigns/190-01.json` | `5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610` |
| `tools/check_disaster_15.py` | `4ceb5aed7e6ec0e62f01224f7a5ee6ec95435bd0ed4339fc27409991a75a8ede` |
| `tools/check_disaster_16.py` | `0589295af89a79c37ed433e82e72e84a60b36db0c44b10b3ae214705b5aa978a` |
| `source/remake/seismic_field.py` | `21d48b68281be4b1e1180cbe30671051a19672b7aac0c9ad0ed3253093827de2` |
| `tests/test_remake_seismic_damage.py` | `fc111dae012f08f6b6dcf8ec83e046f9ea4621e4800d1e4902181b1740bcab93` |
| `tests/browser_ui.spec.mjs` | `4a1b89e5d23198c8084dfbee082b06ea2d9ac5ba8407041636a915315691cf62` |
| Disaster 1.5 對照 4,107 行 | `64dd7e96899e2deb103a0fe6a4c172ec3765294a5427d1da18f4fa33977be183` |
| Disaster 1.6 回執 25 行 | `e6b62aacd46dedfac211d7fdc782c13e93a20f0057e332c3bd85881a1757d754` |
| 第 16 旬範例檔（本次輸出） | `9df76c1f368f488f5e22f1c5aee18933f2b3bd1a4e0735d4ce869182f65ab3c4` |

## 驗收紀錄

- 舊版 4,096 組日曆與 11 條流程均配對，未配對 0；輸出與上版逐位元組相同。新規則八條處置均結束，另驗證運輸預備兵 100 人遇震後剩 97 人，可讀回並完成返程。
- Python 最終 144 項通過。首輪發現舊測試仍把 7 當無效版號，現以 8 驗證拒絕。運輸測試需區分送達與返程，遷徙測試需計入隔旬再遷者。節點與路中分開檢查，確認路中沒有下一城提示時也確實停止前進。
- Chromium 使用單一 worker，桌面 1280 × 800 與觸控模擬 390 × 844 共 16 項通過。首輪跨行文字、既有自動確認與重疊斷路三處測試假設已修正。取消搶修保持存檔一致，搶修後仍顯示下一段未修的前路警示。
- Node 首輪指出新命令缺少對話分類，改為沿用道路救援的靜默回執。重跑 18 組通過，重新打包後另跑兩種尺寸的 Map 1.4 操作均通過。未執行全劇本長期平衡模擬、真機或遠端發佈。
