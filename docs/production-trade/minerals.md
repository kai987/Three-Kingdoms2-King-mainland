# 礦冶與鹽業

### 從產地到貨市

1. 在地圖切換「物產」，打開「物產與礦產」一覽，選「礦場與鹽場」或單一品類。選取一筆會移到入口並選中主管城市。圖標可直接點選，綠色菱形表示正在生產。同城各場分列，清單列出參考經緯度、剩餘批數及依據等級。未開試行也可看產地。
2. 新局從「農政試行」選「⑧ 礦冶與鹽業」。已有官牛商隊的存檔，可在己方城市「軍議 → 生產 → 進階試行」升到第八階段。升級會一併開啟前序規則，本局持續有效。經濟平衡尚待長期比較，預設關閉。
3. 在「軍議 → 生產」開設、擴建或停復工。開設需 60 金，擴建需 120 金，各用一張命令書，每月最多由一批升至兩批。停工與復工免費。餘量跟隨場址，枯竭即止。城池易主或轄境改隸時保留設施與已採量，先停工。
4. 每月廿一日換旬，按現有資糧及庫容採收，每批另耗 10 糧。留足 100 金、500 糧，每城每貨至多 12 批，在製、在途預留倉位。入庫幾批才扣幾批，未採不欠產。海鹽持續供應，其他場址都有上限。洗選、煎煮與碎鹽成本計入鹽場，四種鹽獨立入庫。
5. 任命在城監造後，在工坊排入冶煉。每批原礦煉成一批成品。下單扣料，監造離城期間暫停，完工才入庫。鐵材可再製農具和軍械。二級工坊可用銅、錫各一批和 9 金，30 日合鑄一批青銅。金錠、銀材是實物，不能直接增加府庫現金。
6. 缺礦的城也可從「貨市」買原礦來煉。原礦、成品及鹽適用留存量、月售上限、利潤和對象限制。跨城依既有商路計費、運輸及交割。新增的金錠、銀、銅、錫、鉛、青銅與四種鹽可作易貨對價，鐵材仍看對方幣制與偏好。例如江夏以海鹽向武昌購銅礦，雙向貨物各自運抵，運單可在「商路 → 貿易一覽 → 在途貨物」查看。原有鐵、通用鹽存貨可繼續使用，第八階段停止舊的直接採鐵、採鹽和相關開局贈量。

### 產地與參數

| 出產 | 普通地圖 | 全域戰役 | 每批開採金 | 一級工坊每批冶煉 |
|---|---:|---:|---:|---|
| 金 | 3 | 5 | 14 | 30 日，10 金 |
| 銀 | 4 | 6 | 10 | 30 日，8 金 |
| 銅 | 6 | 8 | 6 | 20 日，6 金 |
| 鐵 | 22 | 24 | 4 | 20 日，5 金 |
| 錫 | 1 | 1 | 7 | 20 日，6 金 |
| 鉛 | 1 | 1 | 5 | 20 日，5 金 |
| 海鹽 | 5 | 6 | 7 | 場內完成 |
| 井鹽 | 4 | 4 | 10 | 場內完成 |
| 岩鹽 | 0 | 2 | 8 | 場內完成 |
| 池鹽 | 1 | 1 | 6 | 場內完成 |
| 合計 | 47 | 58 | | |

數量、批量、工期與金糧均為遊戲參數，不能換算古代實產、礦石品位或探明噸位。[場址表](../../tools/minerals/sites.csv)列出每場的參考位置、批數、類別和下表來源代碼。海鹽的容量欄以 0 表示可再生。安邑鹽池單列池鹽，龜茲與旁遮普鹽嶺兩處岩鹽只在全域戰役出現。

### 史料與定位

採用漢至魏晉的地志、鄰近時代記錄及考古資料。遺址附近 6 處包括冶鐵作坊，區域推定 44 處包括鐵官、鹽官與產區，地質推定 8 處依礦帶或後世開採線索補入。三類都不保證公元 184 至 300 年間逐年開工。鐵官所在地只支持產業區域，坑口取作地圖代表點。域外地名與城市歸屬依遊戲轄境計算，不能據此推論古代政權實際控制該礦。

| 代碼 | 參照資料 | 使用範圍 |
|---|---|---|
| H | [《漢書》地理志](https://zh.wikisource.org/wiki/漢書顏師古註/地理志) | 郡縣鐵官、鹽官、朱提銀、邛都銅、安邑鹽池 |
| HH | [《後漢書》郡國五](https://zh.wikisource.org/wiki/後漢書/卷113) | 博南、賁古、律高、雙柏、俞元等西南礦區 |
| HY | [《華陽國志》蜀志](https://zh.wikisource.org/wiki/華陽國志/卷三) | 臨邛火井、廣都、什邡、郪縣的井鹽 |
| SG | [《三國志》魏書卷三十](https://zh.wikisource.org/zh-hant/三國志/卷30) | 弁辰產鐵與對外交易 |
| WS、WX | [《漢書》西域傳上](https://zh.wikisource.org/wiki/漢書/卷096上)、[西域傳下](https://zh.wikisource.org/wiki/漢書/卷096下) | 莎車鐵山、姑墨銅鐵 |
| JX、SD | [《元和郡縣圖志》卷十](https://zh.wikisource.org/wiki/元和郡縣圖志/卷10)、[山東黃金](https://www.sd-gold.com/cmscontent/1376.html) | 金鄉據後世追述，招遠據膠東金礦帶 |
| ZR、HT | [古代巴克特里亞東緣研究](https://www.persee.fr/doc/crai_0065-0536_2020_num_164_1_97014)、[胡蒂古金礦碳定年研究](https://www.researchgate.net/publication/242365135_Ancient_gold_mining_activity_in_the_Hutti-Muski_greenstone_belt_Karnataka_India_Radiocarbon_perspective) | 澤拉夫尚河谷取金礦帶線索，缺乏同期開採證據。胡蒂取古金礦遺址 |
| GY、IR | [湖南省自然資源廳](https://zrzyt.hunan.gov.cn/zrzyt/xxgk/kxpj2017/201710/t20171026_4625604.html)、[伊朗百科全書銀礦條目](https://www.iranicaonline.org/articles/silver/) | 桂陽、潘傑希爾、安格連。僅取礦帶及後世線索 |
| TS、GX | 鄭州市文物局[鐵生溝](https://wwj.zhengzhou.gov.cn/country/3176658.jhtml)、[古滎](https://wwj.zhengzhou.gov.cn/country/3176630.jhtml) | 漢代冶鐵遺址周邊 |
| TL、TD、TT | [銅綠山遺址研究](https://accscience.com/journal/JCAU/7/2/10.36922/jcau.4898)、[銅陵地方資料](https://www.spp.gov.cn/zdgz/201607/t20160711_131182.shtml)、[昭通地方文史](https://www.ztszx.gov.cn/news/wszl/detail/6378.html) | 大冶、銅陵、堂琅。銅陵採用地質推定 |
| MA、SP | [法國文化部艾娜克考古資料](https://archeologie.culture.gouv.fr/afghanistan/en/a-propos/ainak)、[東南亞銅交換網研究](https://www.sciencedirect.com/science/article/abs/pii/S0305440319300767) | 阿富汗艾娜克、老撾維拉布里銅業 |
| ZJ、GD、JP | [嘉興市志](https://dfz.zj.gov.cn/zlyz/ossfs/h5/ZS-K-330400-1990-001-0301/files/basic-html/page64.html)、[深圳市檔案館](https://www.szdag.gov.cn/dawh/tqssn/content/post_928908.html)、[瀨戶內東部製鹽土器分布](https://www.researchgate.net/figure/Salt-pottery-after-the-Yayoi-period-in-the-eastern-Inland-Sea-area-after-kubo-2010_fig1_315784606) | 海鹽、南頭、瀨戶內沿岸 |
| KR、KK | [巴基斯坦考古部門鹽嶺資料](https://doam.gov.pk/public/heritage-sites/808)、[NASA 庫車鹽構造](https://science.nasa.gov/earth/earth-observatory/salt-glaciers-in-xinjiang-china-86861/) | 岩鹽地質分布，三國年間開採未證 |
| YD、ZW | [鹽城市史](https://www.yancheng.gov.cn/col/col430/index.html)、[扎瓦爾冶煉技術研究](https://www.academia.edu/85468666/Role_of_Materials_Analysis_in_the_Reconstruction_of_Early_Metal_Extraction_Technology_Zinc_and_Silver_Lead_Smelting_at_Zawar_Rajasthan) | [未納入的兩處](../../tools/minerals/unmatched.csv)。鹽瀆落水格，扎瓦爾無可用轄區 |

### 開發約定

- 只在衍生層定位入口。保留原始經緯度、地形與疆界。水岸入口只准微調至附近陸格，已有區號時不得跨區。每次改座標須重驗全部年代的陸格、轄區多邊形和投影。新增場址須有永久代碼、雙語名、證據等級、來源、容量及兩種地圖的預期筆數。
- 每月廿一日玩家與觀戰共用產業換旬，沿用每旬一次的完成標記。工坊先完工，再採收，最後推進運單。預覽與扣帳共用產量計算，按場址表次序分配同城資糧和空位，存檔鍵順序不影響分配。委任經營沿用每勢力每月一次產業行動的預算與命令書，開設場址與冶煉都走正式扣帳。
- 僅按城市集合快取產地索引，新增城市時重新匹配。扶風漆自 196 年 6 月轉新平，河東平陽自 249 年 1 月轉平陽。每輪批量查詢共用在途預留表。庫存、在製、運單、資糧、易主、監造、開工與餘量均讀取當前狀態，地圖切換不結算。
- [驗收紀錄、截圖與復算步驟](../verification/minerals/README.md)及[生產、互市與商隊設計](README.md)。
