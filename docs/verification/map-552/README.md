# Map 5.52 · 封面局部重绘与航道可读性

[打开对照页](index.html) · [验收范围](plan.md) · [数据校验](SHA256SUMS)

## 封面和航道

- 在 927001501e7076d165a7520baa4e341199af9829 的两档 record-106 原件上分别安装同一幅 [局部重绘](crown.png)。前旒跨过面部，后旒垂在发髻后，保留原来的台阶、群臣和人物位置。录入的高清图仍为 3840 × 2160，缩图仍为 1672 × 941。局部之外平均每通道绝对误差上界分别为 0.358 和 0.700。两次封装逐字节一致。参考 [原局部](crown-reference.png)、[实机图局部](detail.png) 和 [画廊](court.jpg)。
- 内河点线与海上虚线使用同一蓝绿墨色 `#61999e`，图例同步，线宽分四档 1.25、1.3、1.7、2.2 CSS 像素。清除了道路和航道共用的降透明度选择器对航道的影响。冻结状态、隐藏图层和纯区域模式仍保留原有语义。没有改动路线与行军数据。
- [浏览器记录](browser.log) 与 [逐档采样](zoom.json) 包括 208 年全域开局预览、手机窄视口和曹操势力进入游戏后的地图。1350 × 880 窗口全屏地图可视区为 1350 × 752，82 段普通内河、77 段海上航道在 16 个加号档位的计算样式全部通过。另测 4 种专题、3 种冰情和两种开关样式。首次脚本因全屏收起工具栏而点击超时，改用玩家可见的地図面板后重跑全部检查。11 组 JS 脚本和 9 项 Python 用例[通过](regression.log)。
- 若地图窗口的 CSS 宽高为 W 和 H，则全图每地图单位像素数为 min(W/2184, H/2100)。乘以屏幕标注的倍率后得到当前比例，百分比显示会四舍五入。线性比例低于 1.4 为远景，1.4 至小于 2.2 为中景，2.2 起为近景。默认 GIS 底图概览为每单位 3 源像素，达到每单位 5 CSS 像素或 2400% 上限时，加载每单位 16 源像素的切片。切片有效内容 2496 × 2400，四周各带 1 像素余边。近景按钮目标为每单位约 8 CSS 像素，受 2400% 上限约束。

## 岛屿与字样

每个剧本建立一次独立全域开局，对比全部城点及经纬度与势力名。[30 个剧本](islands.tsv) 共 6310 个启用城点记录、6840 个城点目录记录和 1778 个势力记录，包含跨剧本重复项。两个检索范围内均无城点，无名称命中，无缺失坐标。此项只判断有无对应据点与势力，地图着色和灾害带另有规则。

[韩国民族文化大百科《耽罗国》](https://encykorea.aks.ac.kr/Article/E0058815) 将济州早期居民与州胡、海上交易联系起来。[首里城公园的历史说明](https://oki-park.jp/shurijo/about/186/) 将琉球统一定在 1429 年。未添加推测的政权、君主或城市。

[日文样张](type.png) 第一行使用现有 Court Brush JP，其来源为 [Yuji Syuku](https://fonts.google.com/specimen/Yuji+Syuku)。另外三行为 [Yuji Boku](https://fonts.google.com/specimen/Yuji+Boku)、[Shippori Mincho](https://fonts.google.com/specimen/Shippori+Mincho)、[Noto Serif JP](https://fonts.google.com/specimen/Noto+Serif+JP)。样张脚本仅在本地 build 获取所用字形。字体来源可能更新，使用 [字样输入摘要](fonts.log) 对比。游戏没有新增字体或联网加载。

## 复算

在仓库根目录使用 Node 24、Sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0、项目 Playwright 1.64.1 和 Python 3.13。保留对照提交以读取两幅原件。按顺序执行，生成结果仅写入 build/m552。浏览器使用独立临时服务器，退出时结束该进程。

```sh
set -e
source tools/map-502/env.sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p build/m552
shasum -a 256 -c docs/verification/map-552/SHA256SUMS
nice -n 15 node tools/map-552/cover.cjs
for f in record-106.webp 4k/record-106.webp; do
  cmp build/m552/$f game/assets/loading/history/$f
done
nice -n 15 python3 tools/map-552/islands.py >build/m552/islands.tsv
cmp build/m552/islands.tsv docs/verification/map-552/islands.tsv
nice -n 15 sh tools/map-552/checks.sh
nice -n 15 node tools/map-552/browser.cjs
nice -n 15 node tools/map-552/review.cjs
nice -n 15 node tools/map-552/type.cjs
```
