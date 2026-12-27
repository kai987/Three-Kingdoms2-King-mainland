# 184 年二月幽州开局核查

**广阳郡治蓟，涿郡治涿。广阳按汉廷地方官府处理。刘备可以作为涿郡义军独立操作，但没有证据表明他当时据有全郡。** 本次仅核查。

## 当前版本

[核查范围](plan.md) · [两种地图的开局记录](result.json) · [复查脚本](check.py)

开发分支 745f2f08。184 年二月新局使用种子 18402，核心图与全域图分别对照选势力预览和实际首旬。两城共四组，全部配对。核查时首先误读了城名字段，改从实际使用的 `catalog.cities` 读取治所、`map_names` 读取郡名后完成核对。

| 地点 | 当前配置 | 史实剧本的处理建议 |
| --- | --- | --- |
| 蓟，内部编号 `yan` | 治所为蓟，郡名套用燕郡，刘焉为君主，驻关羽、简雍、邹靖、张飞、刘焉、刘璋、刘备、刘瑁 | 行政名广阳郡，保留治所蓟。州刺史郭勋、郡太守刘卫。地方官府可由汉廷代表，撤去刘焉的幽州根据地。 |
| 涿，内部编号 `fanyang` | 涿郡、涿县，游戏标中立，无驻将 | 保留地名。刘备、关羽、张飞、简雍作为扶汉义军。独立操作与取得郡守职权分开。 |

旧剧本将蓟的归属来源标成参考其他游戏的适配配置。地图简称还会去除“郡”字。见[开局文件](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/745f2f08/game/data/campaigns/184-02.json)、[地图命名逻辑](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/745f2f08/source/remake/map_presentation.py#L38-L76)。

## 史料边界

- [《后汉书·郡国志五》](https://zh.wikisource.org/zh-hant/後漢書/卷113#幽州)分列涿郡、广阳郡，蓟又是刺史治所。涿县与范阳县当时是两处县级建制。
- [《后汉书·灵帝纪》](https://zh.wikisource.org/zh-hant/後漢書/卷8)将黄巾起事系于二月，广阳黄巾杀刺史、太守系于四月。没有记载二月蓟城已归张角。四月可按局势触发当地起事，避免无条件变更城主。
- [《后汉书·刘焉传》](https://zh.wikisource.org/zh-hant/後漢書/卷75#劉焉)及[《资治通鉴》卷五十九](https://zh.wikisource.org/wiki/資治通鑑_(胡三省音注)/卷059)可核对刘焉、刘虞分任益、幽二州。刘焉在幽州招兵的叙事见[《三国演义》第一回](https://zh.wikisource.org/zh-hans/三國演義/第001回)。不据此推定其在 184 年二月的确切官职或驻地。
- [《三国志·先主传》](https://zh.wikisource.org/zh-hant/三國志/卷32)记张世平、苏双资助刘备及其随邹靖讨黄巾。[《关张传》](https://zh.wikisource.org/zh-hant/三國志/卷36)记关张早年追随。[《简雍传》](https://zh.wikisource.org/zh-hant/三國志/卷38#簡雍)记简雍与刘备自少相识，没给出具体入伍月份。将四人同置于二月开局属于剧本取舍。
- [《三国志·武文世王公传》](https://zh.wikisource.org/zh-hant/三國志/卷20)所记黄初二年封燕公者为曹干，曹宇在黄初三年封下邳王，太和六年改封燕王。关于燕郡之名，[房山区政协地方文史资料第 5 页](https://zx.bjfsh.gov.cn/zxsz/fswszlqb/fswszlqbjj/202510/P020251010737874182724.pdf#page=5)已在曹魏黄初年间使用，不能以 302 年为首次出现的时间。

## 复查

从仓库根目录运行。脚本只在本目录写入核查文件。

```sh
shasum -a 256 -c build/youzhou-745f2f08/inputs.sha256
PYTHONPATH=source python3 -B build/youzhou-745f2f08/check.py
```
