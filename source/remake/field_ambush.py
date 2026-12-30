"""Versioned, paid forest positions for tactic 11 in grid battles."""

from . import battle_experience_v1
from .errors import GameError

FIELD = "field_ambush_rules_version"
VERSION = 310
SLOTS = "field_ambushes"
COST = 100
DAYS = 5


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION):
        raise GameError("操作参数无效。")
    if version:
        state.extension[FIELD] = version


def validate_version(state):
    if FIELD in state.extension and (
        type(state.extension[FIELD]) is not int or state.extension[FIELD] != VERSION
    ):
        raise ValueError("Invalid field ambush rules version")


def place(battle, actor, side):
    ext = battle["extended"]
    point = ext["tactical"]["positions"][str(actor["id"])]
    if side in ext[SLOTS] or actor["troops"] < COST:
        raise GameError("本方已有伏兵，或設伏兵力不足100。")
    actor["troops"] -= COST
    battle_experience_v1.record(
        battle, "loss", target=actor["id"], amount=COST, cause="ambush_deployment"
    )
    ext[SLOTS][side] = dict(
        actor=actor["id"],
        x=point["x"],
        y=point["y"],
        placed=battle["round"],
        remaining=DAYS,
    )


def take(battle, side, path):
    """Only physical forest cells on this command can consume the opponent's slot."""
    from .battle_grid import _field

    slots = battle["extended"][SLOTS]
    trap = slots.get(side)
    if trap is None:
        return None
    terrain = _field(battle)["classes"]
    for point in path:
        x, y = point["x"], point["y"]
        if terrain[y][x] == 0 and max(abs(x - trap["x"]), abs(y - trap["y"])) <= 2:
            del slots[side]
            return trap
    return None


def end_day(battle):
    slots = battle["extended"].get(SLOTS)
    if slots:
        for side, trap in list(slots.items()):
            trap["remaining"] -= 1
            if trap["remaining"] == 0:
                del slots[side]
                label = "攻方" if side == "attackers" else "守方"
                battle["log"].append(
                    f"第{battle['round'] - 1}日結束，{label}伏兵到期，據點（{trap['x'] + 1},{trap['y'] + 1}）解除。"
                )


def validate(state, battle):
    from . import battle_grid

    ext = battle["extended"]
    enabled = state.extension.get(FIELD) == VERSION and "tactical" in ext
    if enabled != (SLOTS in ext):
        raise ValueError("Field ambush campaign and battle versions disagree")
    if not enabled:
        return
    slots = ext[SLOTS]
    if (
        ext["ambush"] is not None
        or not isinstance(slots, dict)
        or not slots.keys() <= set(battle_grid.SIDES)
    ):
        raise ValueError("Invalid field ambush slots")
    for side, row in slots.items():
        if not isinstance(row, dict) or row.keys() != {
            "actor",
            "x",
            "y",
            "placed",
            "remaining",
        }:
            raise ValueError("Invalid field ambush record")
        if not any(
            type(u["id"]) is type(row["actor"]) and u["id"] == row["actor"]
            for u in battle[side]
        ):
            raise ValueError("Field ambush belongs to another side")
        x, y = row["x"], row["y"]
        if (
            type(x) is not int
            or type(y) is not int
            or not 0 <= x < battle_grid.COLUMNS
            or not 0 <= y < battle_grid.ROWS
            or battle_grid._field(battle)["classes"][y][x] != 0
        ):
            raise ValueError("Invalid field ambush forest position")
        if (
            type(row["placed"]) is not int
            or not 1 <= row["placed"] <= battle["round"]
            or type(row["remaining"]) is not int
            or not 1 <= row["remaining"] <= DAYS
            or row["remaining"] != DAYS - (battle["round"] - row["placed"])
        ):
            raise ValueError("Invalid field ambush expiry")
