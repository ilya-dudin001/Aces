"""Начисление итогов вылета: монеты, опыт, ящики, достижения, открытия."""
import random

from . import data, parts_data, pilot_data, campaign_data as C, skins_data, research_data as R


def stat_value(save, key):
    st = save.d["stats"]
    if key == "stars":
        return save.total_stars()
    if key == "parts":
        return sum(1 for v in save.d["parts"].values() if v > 0)
    if key == "level":
        return save.pilot_level()
    if key == "planes":
        return len(save.d["planes"])
    if key == "chapters":
        return C.chapters_done(save)
    return st.get(key, 0)


def grant(save, reward):
    """Выдаёт награду, возвращает текст."""
    kind, val = reward
    if kind == "coins":
        save.add_coins(val)
        return f"{val} монет"
    if kind == "skin":
        save.give_skin(val)
        pid, sid = val.split(":")
        return "Окраска «" + skins_data.skin(pid, sid)["name"] + "»"
    if kind == "part":
        res = save.give_part(val)
        name = parts_data.PART_BY_ID[val]["name"]
        if res == "max":
            save.add_coins(parts_data.RARITY[parts_data.PART_BY_ID[val]["rarity"]]["sell"])
        return "Деталь «" + name + "»"
    return ""


def check_achievements(save):
    """Проверяет и выдаёт новые достижения. Возвращает [(ach, текст награды)]."""
    out = []
    for a in pilot_data.ACHIEVEMENTS:
        if a["id"] in save.d["ach"]:
            continue
        if stat_value(save, a["stat"]) >= a["goal"]:
            save.d["ach"].append(a["id"])
            out.append((a, grant(save, a["reward"])))
    # награда может сама продвинуть другие достижения (например, «детали»)
    if out:
        out += check_achievements(save)
    return out


def open_crate(save, chapter=1, rnd=random):
    w = dict((r, parts_data.RARITY[r]["weight"]) for r in parts_data.RARITY_ORDER)
    if chapter >= 3:
        w.update(C=40, R=34, E=19, L=7)
    rar = rnd.choices(list(w), list(w.values()))[0]
    pool = [p for p in parts_data.PARTS if p["rarity"] == rar and p["price"] > 0 or
            (p["rarity"] == rar and rar == "L")]
    part = rnd.choice(pool)
    res = save.give_part(part["id"])
    coins = 0
    if res == "max":
        coins = parts_data.RARITY[rar]["sell"]
        save.add_coins(coins)
    save.d["stats"]["crates"] = save.d["stats"].get("crates", 0) + 1
    return dict(part=part["id"], result=res, coins=coins)


def research_ready(save, pid):
    """Что можно изучить на самолёте за его опыт прямо сейчас: [(вид, название, иконка)]."""
    out = []
    if not save.owns(pid):
        return out
    xp = save.plane_xp(pid)
    for cid, req in R.children(pid):
        if not save.plane_researched(cid) and save.researched(pid, req) and xp >= R.TREE[cid]["xp"]:
            out.append(("МОЖНО ИЗУЧИТЬ", data.PLANE_BY_ID[cid]["short"], "wingman"))
    for m in R.all_modules():
        if save.researched(pid, m) or not all(save.researched(pid, r) for r in R.requirements(m)):
            continue
        if xp >= R.module_xp(pid, m):
            slot, step = R.parse(m)
            out.append(("МОЖНО ИЗУЧИТЬ", R.module_name(pid, slot, step), R.SLOT_BY_ID[slot]["icon"]))
    return out


def apply_result(save, res):
    """Записывает результат вылета в сохранение. Возвращает сводку для экрана итогов."""
    m = C.MISSION_BY_ID[res["mission"]]
    before_done = save.missions_done()
    before_level = save.pilot_level()
    summary = dict(xp=0, levels=0, crates=[], achievements=[], unlocks=[], first=False, chapter_done=False)
    total = res["coins"] + res["reward"]
    save.add_coins(total)
    st = save.d["stats"]
    for k, v in res.get("stats", {}).items():
        if k == "best_combo":
            st[k] = max(st.get(k, 0), v)
        else:
            st[k] = st.get(k, 0) + v
    crates = res.get("crates", 0)
    if res["victory"]:
        prev_stars = save.stars(m["id"])
        first = save.record_mission(m["id"], res["stars"], res["score"])
        summary["first"] = first
        if first and m["id"] == C.chapter_final(C.CHAPTER_BY_ID[m["chapter"]]):
            summary["chapter_done"] = True
            crates += 1
        if res["stars"] == 3 and prev_stars < 3:
            crates += 1
    xp = res["score"] // 40 + res["kills"] * 3 + ((150 + 40 * m["level"]) if res["victory"] else 40)
    save.d["pilot"]["xp"] += xp
    summary["xp"] = xp
    # опыт самолёта: опыт пилота × множитель; 5% от него дополнительно — в свободный
    pid = res.get("plane") or save.d["selected"]
    before_ready = research_ready(save, pid)
    pxp = int(xp * R.PLANE_XP_MULT)
    summary["plane"] = pid
    summary["plane_xp"] = pxp
    summary["free_xp"] = save.add_plane_xp(pid, pxp)
    fresh = [it for it in research_ready(save, pid) if it not in before_ready]
    summary["unlocks"] += fresh[:2]
    summary["levels"] = save.pilot_level() - before_level
    for _ in range(crates):
        summary["crates"].append(open_crate(save, m["chapter"]))
    after_done = save.missions_done()
    if after_done > before_done:
        for p in parts_data.PARTS:
            if p["price"] and before_done < p["unlock"] <= after_done:
                summary["unlocks"].append(("ДЕТАЛЬ", p["name"], p["icon"]))
    summary["achievements"] = check_achievements(save)
    save.write()
    return summary
