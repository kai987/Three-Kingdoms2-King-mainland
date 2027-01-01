"""Compare the published history supplement to the full campaign catalog."""
import json
from pathlib import Path
from tools.kin37.build import roster

library = roster()
data = json.loads(Path("game/lineage-data.js").read_text().split("GameLineageData=")[1].rstrip(";\n"))
people = data["people"]
women = [(i, row[1]) for i, row in enumerate(people) if row[2] == "female" and row[0].startswith("@")]
registered = [row for row in people if row[2] == "female" and row[0] in library]
assert len(women) + len(registered) == sum(p[2] == "female" for p in people)
names = {row["name"] for row in library.values()}
assert not names.intersection(n for _, n in women)

groups = [[], []]
for i, name in women:
    ties = [[], [], [], []]
    for kind, a, b, *_ in data["edges"]:
        if i in (a, b):
            pos = {"p": 2 if i == a else 0, "w": 1, "s": 3}[kind]
            ties[pos].append(people[b if i == a else a][1])
    cells = ["、".join(sorted(entries)) or "—" for entries in ties]
    groups[0 if sum(map(len, ties)) > 1 else 1].append("| " + " | ".join([name, *cells]) + " |")

lines = [
    "# 史实家谱中的未登场女性", "",
    f"对照 {len(library):,} 个游戏人物身份和家谱的 {len(people)} 个节点。家谱中有 {len(registered)} 位女性已关联游戏身份，另有 {len(women)} 位使用家谱专属身份。这里只列后者，未计入已有人物但在某个剧本尚未出生、在野或未到出仕年龄的情况。", "",
    "表中保留数据原名。破折号表示家谱未收录这项关系。配偶栏包括侧室。记录来自游戏内关系表，称号、同姓和异名仍需在正式建角前核对。未推定姓名、生卒年、出仕时间或能力值。", "",
    "优先建议仇昭儀、劉夫人、蔡氏（羊衜妻）、袁夫人、周氏与董貴人。她们能连接多位现有人物。虞氏虽只有一条婚姻记录，也可补全曹叡的家庭。", "",
]
for title, rows in zip(("家谱已有多条关系", "家谱仅有一条关系"), groups):
    lines += [f"## {title}（{len(rows)} 人）", "", "| 姓名或称号 | 父母 | 配偶 | 子女 | 兄弟姐妹 |",
              "| --- | --- | --- | --- | --- |", *rows, ""]
Path("docs/verification/map82/women.md").write_text("\n".join(lines))
