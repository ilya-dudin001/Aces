"""Данные игры для Godot (game.json): всё берётся из Python-модулей игры, ничего не дублируется.

Самолёты, дерево исследований и модули с ценами, ветки улучшений и таблицы Loadout,
детали оснащения, навыки и уровни пилота, достижения, окраски, кампания (главы, миссии,
условия звёзд, штабная карта), сложность, характеристики врагов и формат сохранения.
"""
import json
import os

from aces import campaign_data as C, data, parts_data as PD, pilot_data as PIL, research_data as R, skins_data
from aces.game import loadout as LO
from aces.game.missions import star_texts
from aces import save as SAVE

# что бой в 3D уже умеет (tools/voxel → godot/scripts/battle): штурм и охота без боссов
PLAYABLE_TYPES = ("assault", "hunt")
PLAYABLE_HUNT = ("radar", "tiger")


def playable(m):
    g = m.get("goal") or {}
    return (m["type"] in PLAYABLE_TYPES and not m.get("boss")
            and (m["type"] != "hunt" or g.get("kind") in PLAYABLE_HUNT))


def _plane(p):
    pid = p["id"]
    node = R.TREE[pid]
    modules = []
    for s in R.SLOTS:
        for step in range(R.steps(s["id"])):
            mid = R.mid(s["id"], step)
            modules.append(dict(id=mid, slot=s["id"], step=step, name=R.module_name(pid, s["id"], step),
                                xp=R.module_xp(pid, mid) if step else 0, price=R.module_price(pid, mid) if step else 0,
                                reqs=R.requirements(mid) if step else [], effects=R.effect_lines(s["id"], step)))
    return dict(p, tree=dict(col=node["col"], row=node["row"], xp=node["xp"],
                             parents=[list(x) for x in node["parents"]]),
                children=[list(x) for x in R.children(pid)], modules=modules,
                skins=[dict(id=k["id"], name=k["name"], desc=k["desc"], unlock=list(k["unlock"]))
                       for k in skins_data.skins_for(pid)])


def _mission(m):
    out = {k: v for k, v in m.items() if k not in ("pos",)}
    out["air"] = [list(a) for a in m["air"]]
    out["ground"] = [list(a) for a in m["ground"]]
    out["star_texts"] = star_texts(m)
    out["playable"] = playable(m)
    return out


def build():
    from aces.scenes import campaign as CS
    return dict(
        planes=[_plane(p) for p in data.PLANES],
        special_names=data.SPECIAL_NAMES, gun_names=data.GUN_NAMES,
        tracks=data.TRACKS,
        slots=[dict(id=s["id"], name=s["name"], icon=s["icon"], desc=s["desc"], lv=s["lv"]) for s in R.SLOTS],
        cross_req=R.CROSS_REQ, tree_rows=R.ROWS, tree_cols=R.COLS,
        research=dict(free_share=R.FREE_SHARE, convert_chunk=R.CONVERT_CHUNK, convert_rate=R.CONVERT_RATE,
                      plane_xp_mult=R.PLANE_XP_MULT),
        loadout_tables=dict(DMG=LO.DMG, ROF=LO.ROF, ARM=LO.ARM, ENG=LO.ENG, CRIT=LO.CRIT, BSPD=LO.BSPD,
                            STRIKES=LO.STRIKES, STRIKE_DMG=LO.STRIKE_DMG),
        parts=dict(categories=PD.CATEGORIES, rarity=PD.RARITY, rarity_order=PD.RARITY_ORDER, parts=PD.PARTS,
                   starter=PD.STARTER, stat_text=PD.STAT_TEXT, heavy_text=PD.HEAVY_TEXT),
        pilot=dict(max_level=PIL.MAX_LEVEL, xp_base=300, xp_step=140, branches=PIL.BRANCHES, perks=PIL.PERKS,
                   row_req=[PIL.row_requirement(r) for r in range(6)]),
        achievements=[dict(a, reward=list(a["reward"])) for a in PIL.ACHIEVEMENTS],
        campaign=dict(chapters=[dict({k: v for k, v in ch.items() if k != "missions"},
                                     missions=[m["id"] for m in ch["missions"]]) for ch in C.CHAPTERS],
                      missions=[_mission(m) for m in C.MISSIONS], types=C.MISSION_TYPES, weather=C.WEATHER,
                      times=C.TIMES, land=CS.LAND, ch_center=CS.CH_CENTER,
                      map_size=[CS.MAP_RECT.width, CS.MAP_RECT.height]),
        difficulty=data.DIFFICULTY, air=data.AIR, ground=data.GROUND, boss_names=data.BOSS_NAMES,
        save_default=SAVE.DEFAULT, save_version=SAVE.VERSION,
    )


def bake(path):
    d = build()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    n = sum(1 for m in d["campaign"]["missions"] if m["playable"])
    print(f"данные игры: {os.path.getsize(path) // 1024} КБ, миссий играбельно в 3D: {n} из {len(d['campaign']['missions'])}")
    return d


def playable_ids():
    return [m["id"] for m in C.MISSIONS if playable(m)]
