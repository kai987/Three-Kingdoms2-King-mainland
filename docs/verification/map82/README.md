# 兰伯特投影、观战缩放和家谱验收

[验收范围](plan.md) · [史实家谱未登场女性](women.md) · [浏览器逐帧记录](browser.json) · [地图回归输出](maps.txt) · [家谱、构建和浏览器测试](checks.txt)

## 结果

通过 50 个地图测试脚本、11 项家谱和 36 项网页构建单元测试。家谱及肖像脚本、桌面与触屏模拟的 4 项 Playwright 测试均通过。

主地图的区域兰伯特视图原先绕过了分期 GIS。现在从同一季节底图、近景切片和分期记录转换。近景只处理可视范围，按屏幕密度选择最高 16 像素每单位的原图。地图转换在线程中执行，不支持时按行分批处理。全域战役仍保留完整的等距圆柱地图，避免裁掉边疆城池。史图弹窗的两种投影都改用当前季节的总览图，史图政区和陆地蒙版沿用原有独立图层。区域兰伯特视图的人工渠岸按投影后的河道路径绘制，保留原始地理资料、运输费用和通行规则。

- 比对 30 个分期，6,160 个城址记录、25,117 条道路或水路等路径、3,565 个港口避让点的投影一致，计数含跨期重复。重复调用命中相同的分期图层。
- 184 年 2 月区域地图的 193 个城址往返投影最大误差为 0.001 地图单位。对比 221 个采样点与当前冬季原图的双线性采样，单个 RGB 通道最大差值为 Chromium 1.47、WebKit 0.51 以内，取值范围为 0 至 255。
- 辽东公孙氏用深绛色 `#190005`，曹魏保留 `#2467ac`。核对 227 年 2 月辽东和范阳的实际城旗。29 个剧本共 2,855 组势力配色通过原有距离标准，其中 553 组开局接壤。琥珀色试案未通过刘虞等势力的色差检查，已舍弃。
- 两种浏览器中切换势力箭头与文字中心偏差均为 0 CSS 像素。曹叡家谱中曹霖的生母仇昭儀使用现有的黄底姓氏牌。未添加新头像、可操作人物或战役关系。

![仇昭仪字牌](mother.png)　![切换势力](arrow.png)

![现行冬季底图转换后的兰伯特近景](lambert.png)

## 黄巾之乱第 34 旬存档

给总览图请求额外加 290 毫秒延迟。在 16 次固定镜头切换（1 至 32 倍再回退）之后用滚轮及拖动或双指手势反向缩放。下表统计没有已加载总览图的采样帧。不同浏览器的采样总帧数随运行变化。触控项为 Chromium 模拟 390 × 844、DPR 3，桌面为 1728 × 900、DPR 1.5。

| 环境 | 对照空档帧 / 总帧 | 修改后空档帧 / 总帧 |
| --- | ---: | ---: |
| Chromium | 32 / 384 | 0 / 417 |
| WebKit | 2 / 174 | 0 / 173 |
| Chromium 触屏模拟 | 16 / 322 | 0 / 325 |

新旧图在加载完成后交接，取消或失败时保留已显示的图。旧 GPU 图层超出覆盖范围或退出近景时释放。地图视口独立裁切。两组都未捕获 GPU 地形图层覆盖不足，截图里的黑色矩形未能稳定复现。加载事件与几何检测不能排除特定设备的合成异常。六次存档回放的起止校验值均一致。未在实体手机上验证。

`browser.json` 中每条帧记录依次为倍率、总览图名、GPU 地形层、覆盖不足、隐藏但缺少 GPU 替代的总览图、就绪近景数、是否有已加载总览图。载入状态按 SVG 图像的 load 事件记录。最初使用文档捕获监听在 Chromium 中漏报，已改为对图像单独监听，重新运行两组。[构建切换期间的未配对样本](interrupted-build.json)遇到本地文件替换和切片请求 404，未纳入表中。静态包就绪后重跑。开发中发现的变量作用域、空边缘图层、测试选择器同时命中油画层问题均已修正并复验。

## 复算

以仓库根目录为工作目录，按项目说明安装浏览器测试和地图依赖，加载 `tools/map-502/env.sh`，使用 Node 24 和项目 Python 环境。保留用户提供的存档在本地，通过 SAVE 环境变量指定路径。Git 中只保存测试结果和校验值。对照版使用 6dc24843d228dc181963533b852876a7911adb69 独立工作树，先在其中运行同一条静态构建命令，将输出指向当前目录下 build/map82/old 的绝对路径。两份静态包都完成后启动仅限本机的服务。

```sh
export PYTHONPATH="$PWD/source:$PWD:$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 tools/map82/report.py
python3 tools/map82/women.py
bash tools/map-545/check.sh
node tests/test_remake_lineage.cjs
node tests/test_remake_portraits.cjs
python3 -B -m unittest test_remake_lineage test_remake_web_build
python3 -I -S -B game/build_web.py --output build/map82/new
python3 -m http.server 19192 --bind 127.0.0.1 -d build/map82
```

另一终端运行以下命令。最后一条会用本轮数据更新浏览器记录。

```sh
for client in chromium webkit touch
do
  node tools/map82/zoom.cjs old "$client"
  node tools/map82/zoom.cjs new "$client"
done
node tools/map82/ui.cjs chromium
node tools/map82/ui.cjs webkit
tools/browser-tests/node_modules/.bin/playwright test -c tools/map82/playwright.config.mjs -g 'city road beds|map mouse/touch pan'
python3 tools/map82/report.py --collect
```

验收时对照包 8,924 个文件，内容 SHA-256 为 `149f2a2e503baa96a15bb7e8d3e7dbf09088f57d483b9e605f1f36547424eab8`。修改后 8,925 个文件，内容 SHA-256 为 `a2583f770f324426171abf6f45d94bb38830c4b56a0b786b50c792bf354e86fd`。以构建脚本的 content_sha256 口径记录。源文件与验收材料可从仓库根目录用 `shasum -a 256 -c docs/verification/map82/SHA256SUMS` 核验。
