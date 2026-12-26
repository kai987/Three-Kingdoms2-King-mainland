"""Rebuild the B adjudication tables from the signed inputs and the decision sheet."""
import csv
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace as NS

from remake import battle_command, city_development, diplomacy, domestic, facilities, tactical_ai
from remake.campaign_expansion import TACTICS
from remake.officers import OfficerProfile

DOC = Path("docs/verification/map-547-b")
DATA = Path("game/data")
FIELDS = ("leadership", "martial_strength", "intellect", "politics", "charisma")


def table(name, rows):
    with (DOC / name).open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, delimiter="\t", lineterminator="\n").writerows(rows)


def decisions():
    """The human decision is the final vector. Check the displayed diff independently."""
    with (DOC.parent / "map-547/review.tsv").open() as stream:
        votes = list(csv.DictReader(stream, delimiter="\t"))
    assert len(votes) == len({r["id"] for r in votes}) == 72
    originals = {r["group"]: r for r in votes}
    assert sorted(originals) == [f"{c}{i:02}" for c in "AB" for i in range(1, 37)]
    final = {}
    rows = [["编号", "人物ID", "姓名", "现值", "初议", "复议", *"统武智政魅", "改动", "可信度"]]
    for line in (DOC / "README.md").read_text().splitlines():
        if not line.startswith("| B"):
            continue
        key, name, diff, values, confidence, reason = map(str.strip, line.strip("|").split("|"))
        row = originals[key]
        assert key not in final and row["name"] == name and "https://zh.wikisource.org/wiki/" in reason
        nums = list(map(int, values.split()))
        assert len(nums) == 5 and all(1 <= x <= 100 for x in nums)
        changes = [f"{field}{a}→{b}" for field, a, b in
                   zip("统武智政魅", map(int, row["original"].split()), nums, strict=True) if a != b]
        assert diff == ("、".join(changes) or "维持"), (key, changes)
        final[key] = nums
        rows.append([key, row["id"], name, row["original"], row["proposal"], row["reviewed"],
                     *nums, diff, confidence])
    assert set(final) == {k for k in originals if k.startswith("B")}
    return originals, final, rows


def catalogs(votes):
    paths = [DATA / p for folder in ("campaigns", "supplements")
             for p in json.loads((DATA / folder / "index.json").read_text())["catalogs"]]
    assert len(paths) == len(set(paths)) == 30
    refs = {r["person_id"]: r["stats"] for kind in ("san14-abilities", "san14-dlc-abilities")
            for r in json.loads(Path("game/config/references", kind + ".json").read_text())["abilities"]}
    assert len(refs) == 1004
    rows = [["剧本名册", "A组对照", "B组配对", "未配对"]]
    study = None
    for path in paths:
        data = json.loads(path.read_text())
        people = {p["person_id"]: p for p in data["people"]}
        ids = Counter(p["person_id"] for p in data["people"])
        rules = {k: data["facility_rules"][k] for k in ("study_bands", "study_cap")}
        if study is None:
            study = rules
        assert study == rules, path
        counts = Counter()
        for key, row in votes.items():
            pid = row["id"]
            assert ids[pid] == 1, (path, key, pid, ids[pid])
            raw = people[pid]["profile"]
            assert raw["source_stats"] == refs[pid], (path, pid)
            assert [refs[pid][f] for f in FIELDS] == list(map(int, row["original"].split())), pid
            p = OfficerProfile.from_catalog(raw, person_id=pid)
            expected = row["reviewed" if key.startswith("A") else "original"]
            assert [getattr(p, f) for f in FIELDS] == list(map(int, expected.split())), (path, pid)
            counts[key[0]] += 1
        rows.append([str(path), counts["A"], counts["B"], len(votes) - counts.total()])
    return rows, study


def probe(pid, nums, rules):
    ldr, strength, intel, civil, charm = nums
    officer = NS(runtime_id=1, person_id=pid, profile=NS(**dict(zip(FIELDS, nums)), virtue=charm))
    game = NS(catalog=NS(data={"facility_rules": rules}), _march_ids=lambda state: set())
    city = NS(id="x", owner="f", reserves=1000, gold=100, grain=1000, roster=NS(officer_ids=[]))
    post = dict(military=1, policy=dict(gold_floor=0, grain_floor=0))
    state = NS(cities={"x": city}, officers={1: officer}, extension={
        "domestic": dict(factions={"f": post}, cities={"x": dict(morale=50)}),
        "facilities": dict(study={}), diplomacy.KEY: dict(version=diplomacy.CURRENT),
    })
    cap = 1 + 2 * sum(intel >= i for i in (40, 60, 75, 85))
    for tier in range(8):
        officer.tier = tier
        assert tactical_ai.maximum_tactic(officer) == cap, (pid, tier)
    q = facilities._study_quote(game, state, officer)
    study = [q[k] for k in ("gold", "after_min", "after_max")] if q else []
    assert study == ([30, intel+5, intel+9] if intel <= 30 else [20, intel+8, intel+12] if intel <= 60
                     else [10, intel+6, min(89, intel+10)] if intel <= 79 else []), pid
    p = officer.profile
    effects = [battle_command.scale(ldr), domestic.training_preview(game, state, "x", eligible={1})["gain"],
               battle_command.burst(p), city_development.development_skill(p, "land"),
               city_development.development_skill(p, "industry"),
               diplomacy.gift_chance(state, 50, intel, charm, civil),
               diplomacy.alliance_chance(50, intel, charm, civil)]
    score = intel + charm + 2*civil
    assert effects == [700 + 6*ldr, 2 + (3*ldr + 2*strength)//125, (6*strength + 4*intel)//5,
                       (3*civil + intel + 2)//4, (3*intel + civil + 2)//4,
                       min(100, 50 + score//8), min(100, 14 + score//5)], (pid, effects)
    return [cap, "/".join(map(str, study)) or "不可", *effects]


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks")
    votes, final, values = decisions()
    matches, rules = catalogs(votes)
    effects = [["编号", "姓名", "最高战术编号", "修学(金/最低/最高)", "攻防倍率‰", "每旬训练",
                "战法基础伤害", "农业开发能力", "商业开发能力", "亲善%", "同盟%", "新增可学战术"]]
    count = Counter()
    revised, tactics, lost_study, training = [], [], [], []
    for key, nums in final.items():
        row = votes[key]
        current = list(map(int, row["original"].split()))
        if nums != current:
            count["changed"] += 1
        if nums != list(map(int, row["reviewed"].split())):
            revised.append(key)
            print("revised", key, row["name"], nums)
        for field, a, b in zip("统武智政魅", current, nums, strict=True):
            if a != b:
                count[field] += 1
                count["up" if a < b else "down"] += 1
        before, after = [probe(row["id"], v, rules) for v in (current, nums)]
        skills = "、".join(t[0] for t in TACTICS[before[0]+1:after[0]+1])
        if skills:
            tactics.append(key)
        if before[1] != "不可" and after[1] == "不可":
            lost_study.append(key)
        if before[3] != after[3]:
            training.append(key)
        if key in tactics + lost_study + training:
            print(row["name"], before[:4], after[:4], skills or "—")
        effects.append([key, row["name"], *[a if a == b else f"{a}→{b}"
                        for a, b in zip(before, after, strict=True)], skills or "—"])
    print(len(matches)-1, "catalogs,", sum(r[2] for r in matches[1:]), "B pairs,",
          sum(r[3] for r in matches[1:]), "unmatched,", len(final)*2*8, "tactic checks", dict(count))
    assert revised == ["B08", "B25"]
    assert count == dict(changed=34, up=31, down=4, 统=9, 武=1, 智=13, 政=8, 魅=4)
    assert tactics == ["B05", "B09", "B15", "B35", "B36"]
    assert lost_study == ["B18"] and training == ["B19"]
    table("values.tsv", values)
    table("catalogs.tsv", matches)
    table("effects.tsv", effects)


if __name__ == "__main__":
    main()
