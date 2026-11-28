"""Исследования в духе World of Tanks: дерево самолётов и модули.

Опыт самолёта копится в бою на конкретной машине (опыт пилота × 1.5,
ещё 5% от него уходит в свободный опыт). Им изучаются модули этого самолёта и следующие самолёты
дерева. Изученный модуль покупается за монеты и сразу ставится на самолёт.

Модуль задаёт уровни прежних веток улучшений (dmg, rof, pattern, armor,
engine, special, strike, aim), поэтому формулы характеристик в Loadout
остались прежними: топовые модули дают те же максимумы, что и полностью
прокачанные ветки.
"""
from . import data

# ------------------------------------------------------------------
# СЛОТЫ МОДУЛЕЙ
# lv — уровни веток на каждом шаге цепочки (шаг 0 — стоковый модуль).
# xp — базовая стоимость исследования шага (умножается на эпоху самолёта).
# ------------------------------------------------------------------
SLOTS = [
    dict(id="gun", name="Вооружение", icon="dmg", xp=[0, 300, 650, 1100],
         lv={"dmg": [0, 2, 4, 6], "rof": [0, 2, 4, 6], "pattern": [0, 1, 3, 5]},
         desc="Пулемёты и пушки: урон, темп огня и число потоков."),
    dict(id="engine", name="Мотор", icon="engine", xp=[0, 350, 850],
         lv={"engine": [0, 2, 5]},
         desc="Мощность мотора: скорость и манёвренность."),
    dict(id="airframe", name="Планер", icon="armor", xp=[0, 300, 750],
         lv={"armor": [0, 3, 6]},
         desc="Усиленный силовой набор и бронирование: запас прочности."),
    dict(id="sight", name="Прицел", icon="aim", xp=[0, 250, 650],
         lv={"aim": [0, 2, 5]},
         desc="Прицельное оборудование: шанс крита и скорость снарядов."),
    dict(id="pylon", name="Подвеска", icon="special", xp=[0, 300, 750],
         lv={"special": [0, 2, 5]},
         desc="Вторичное оружие: чаще, больше, мощнее."),
    dict(id="radio", name="Радио", icon="radio", xp=[0, 250, 650],
         lv={"strike": [0, 2, 4]},
         desc="Связь с землёй: больше вызовов звена бомбардировщиков."),
]
SLOT_BY_ID = {s["id"]: s for s in SLOTS}

# Тяжёлое вооружение требует усиленного крыла.
CROSS_REQ = {"gun3": "airframe1"}

# ------------------------------------------------------------------
# ДЕРЕВО САМОЛЁТОВ
# col — колонка (эпоха I–VI), row — ряд (0 — Великобритания, 1 — США, 2 — СССР).
# parents — [(родитель, модуль родителя, открывающий исследование)].
# xp — стоимость исследования самолёта (опыт родителя + свободный).
# ------------------------------------------------------------------
TREE = {
    "hurricane": dict(col=0, row=0, parents=[], xp=0),
    "p40": dict(col=0, row=1, parents=[("hurricane", "pylon1")], xp=1200),
    "spitfire": dict(col=1, row=0, parents=[("hurricane", "engine1")], xp=2600),
    "yak3": dict(col=1, row=2, parents=[("hurricane", "gun1")], xp=2400),
    "p47": dict(col=2, row=1, parents=[("p40", "engine1")], xp=4200),
    "il2": dict(col=2, row=2, parents=[("yak3", "airframe1")], xp=4200),
    "p38": dict(col=3, row=1, parents=[("p47", "engine2")], xp=6500),
    "la7": dict(col=3, row=2, parents=[("il2", "engine2")], xp=6500),
    "mosquito": dict(col=4, row=0, parents=[("spitfire", "engine2"), ("la7", "gun2")], xp=9000),
    "p51": dict(col=4, row=1, parents=[("p38", "engine2")], xp=9000),
    "tempest": dict(col=5, row=0, parents=[("mosquito", "engine2")], xp=12500),
    "meteor": dict(col=5, row=1, parents=[("p51", "engine2"), ("tempest", "engine2")], xp=14000),
}
ROWS = ["ВЕЛИКОБРИТАНИЯ", "США", "СССР"]
COLS = ["I", "II", "III", "IV", "V", "VI"]


def children(pid):
    """[(потомок, модуль-требование)] для самолёта."""
    out = []
    for cid, node in TREE.items():
        for par, mod in node["parents"]:
            if par == pid:
                out.append((cid, mod))
    return out


# ------------------------------------------------------------------
# НАЗВАНИЯ МОДУЛЕЙ
# ------------------------------------------------------------------
GUNS = {
    "hurricane": ["8 × Browning .303", "Ленты De Wilde", "12 × Browning .303", "4 × Hispano Mk.II"],
    "p40": ["4 × M2 Browning", "6 × M2 Browning", "M2, ленты 281 патр.", "6 × M2, бронебойные"],
    "yak3": ["ШВАК + УБС", "ШВАК + 2 × УБС", "ВЯ-23 + 2 × УБС", "3 × Б-20 (Як-3П)"],
    "spitfire": ["8 × Browning .303", "2 × Hispano + 4 × .303", "2 × Hispano + 2 × .50", "4 × Hispano (крыло C)"],
    "il2": ["2 × ШВАК + 2 × ШКАС", "2 × ВЯ-23 + 2 × ШКАС", "ВЯ-23, ленты 150 сн.", "2 × НС-37"],
    "p47": ["6 × M2 .50", "8 × M2 .50", "8 × M2, ленты 425 патр.", "8 × M2, бронебойные"],
    "p38": ["Hispano + 4 × M2", "Ленты увеличенной ёмк.", "Сведённая батарея", "Hispano M2 + 4 × M2"],
    "la7": ["2 × ШВАК", "2 × ШВАК, форс. темп", "3 × Б-20", "3 × Б-20, ленты"],
    "p51": ["4 × M2 .50", "6 × M2 .50", "6 × M2, ленты 400 патр.", "6 × M2, бронебойные"],
    "mosquito": ["4 × Browning .303", "4 × Hispano", "4 × Hispano + 4 × .303", "Molins 57 мм + 4 × .303"],
    "tempest": ["4 × Hispano Mk.II", "4 × Hispano Mk.V", "Mk.V, ленты 200 сн.", "4 × Hispano, бронебойные"],
    "meteor": ["4 × Hispano Mk.III", "4 × Hispano Mk.V", "Mk.V, ленты 195 сн.", "4 × Hispano, разрывные"],
}
ENGINES = {
    "hurricane": ["Merlin II", "Merlin III", "Merlin XX"],
    "p40": ["Allison V-1710-39", "Allison V-1710-81", "Packard V-1650-1"],
    "yak3": ["ВК-105ПФ", "ВК-105ПФ2", "ВК-107А"],
    "spitfire": ["Merlin 61", "Merlin 66", "Merlin 70"],
    "il2": ["АМ-38", "АМ-38Ф", "АМ-42"],
    "p47": ["R-2800-21", "R-2800-59", "R-2800-59, впрыск воды"],
    "p38": ["V-1710-89", "V-1710-111", "V-1710-111, форсаж"],
    "la7": ["АШ-82ФН", "АШ-82ФН, форсаж", "АШ-83"],
    "p51": ["Packard V-1650-3", "Packard V-1650-7", "V-1650-7, 150 октан"],
    "mosquito": ["Merlin 21", "Merlin 23", "Merlin 25"],
    "tempest": ["Napier Sabre IIA", "Napier Sabre IIB", "Napier Sabre V"],
    "meteor": ["Rolls-Royce Welland", "Rolls-Royce Derwent I", "Rolls-Royce Derwent V"],
}
NATION_KEY = {"Великобритания": "uk", "США": "us", "СССР": "su"}
SIGHTS = {
    "uk": ["Кольцевой прицел", "Коллиматор GM.2", "Гироприцел Mk.II"],
    "us": ["Кольцевой прицел", "Коллиматор N-3B", "Гироприцел K-14"],
    "su": ["Кольцевой прицел", "Коллиматор ПБП-1", "Гироприцел АСП-1Н"],
}
RADIOS = {
    "uk": ["Радио TR.9D", "Радио TR.1133", "Радио TR.1143"],
    "us": ["Радио SCR-274N", "Радио SCR-522", "Радио AN/ARC-3"],
    "su": ["Без радио", "РСИ-3 «Орёл»", "РСИ-4 «Малютка»"],
}
AIRFRAMES = {
    "il2": ["Бронекорпус 4-7 мм", "Бронекорпус 6-12 мм", "Двухместный бронекорпус"],
    "mosquito": ["Деревянный планер", "Усиленный набор", "Бронеплиты экипажа"],
    "meteor": ["Серийный планер", "Усиленное крыло", "Бронированная кабина"],
}
AIRFRAME_DEFAULT = ["Серийный планер", "Усиленное крыло", "Бронеспинка"]
PYLONS = {
    "cannon": ["Курсовая пушка", "Пушка, длинная лента", "Крупнокалиберная пушка"],
    "bombs": ["Бомбодержатель", "Двойной бомбодержатель", "Усиленные бомбодержатели"],
    "rockets": ["Направляющие × 2", "Направляющие × 4", "Направляющие × 8"],
}


def module_name(pid, slot, step):
    p = data.PLANE_BY_ID[pid]
    nat = NATION_KEY.get(p["nation"], "uk")
    if slot == "gun":
        return GUNS[pid][step]
    if slot == "engine":
        return ENGINES[pid][step]
    if slot == "airframe":
        return AIRFRAMES.get(pid, AIRFRAME_DEFAULT)[step]
    if slot == "sight":
        return SIGHTS[nat][step]
    if slot == "radio":
        return RADIOS[nat][step]
    return PYLONS[p["special"]][step]


def mid(slot, step):
    return f"{slot}{step}"


def parse(module_id):
    return module_id[:-1], int(module_id[-1])


def steps(slot):
    return len(SLOT_BY_ID[slot]["xp"])


def all_modules():
    """Все исследуемые модули самолёта (без стоковых), по порядку слотов."""
    return [mid(s["id"], k) for s in SLOTS for k in range(1, steps(s["id"]))]


def era(pid):
    return TREE[pid]["col"] + 1


def module_xp(pid, module_id):
    slot, step = parse(module_id)
    mult = 0.6 + 0.4 * era(pid)
    return int(round(SLOT_BY_ID[slot]["xp"][step] * mult / 50) * 50)


def module_price(pid, module_id):
    """Цена в монетах = цена тех же уровней старых веток улучшений."""
    slot, step = parse(module_id)
    p = data.PLANE_BY_ID[pid]
    total = 0
    for tid, lvls in SLOT_BY_ID[slot]["lv"].items():
        tr = data.TRACK_BY_ID[tid]
        for lv in range(lvls[step - 1], lvls[step]):
            total += data.track_cost(tr, p, lv)
    return total


def requirements(module_id):
    """Модули, которые нужно изучить до этого."""
    slot, step = parse(module_id)
    out = []
    if step > 1:
        out.append(mid(slot, step - 1))
    if module_id in CROSS_REQ:
        out.append(CROSS_REQ[module_id])
    return out


def track_levels(installed):
    """{ветка: уровень} по словарю {слот: шаг} установленных модулей."""
    out = {t["id"]: 0 for t in data.TRACKS}
    for s in SLOTS:
        step = installed.get(s["id"], 0)
        for tid, lvls in s["lv"].items():
            out[tid] = lvls[step]
    return out


# ------------------------------------------------------------------
# ОПИСАНИЕ ЭФФЕКТОВ
# ------------------------------------------------------------------
def effect_lines(slot, step):
    """Строки «что даёт модуль» — суммарный эффект на этом шаге."""
    from .game import loadout as L
    lv = {tid: lvls[step] for tid, lvls in SLOT_BY_ID[slot]["lv"].items()}
    out = []
    if slot == "gun":
        out.append(f"Урон +{int(L.DMG[lv['dmg']] * 100)}%")
        out.append(f"Темп огня +{int(L.ROF[lv['rof']] * 100)}%")
        out.append(f"Потоков огня: {2 + lv['pattern']}")
    elif slot == "engine":
        out.append(f"Скорость +{int(L.ENG[lv['engine']] * 100)}%")
    elif slot == "airframe":
        out.append(f"Броня +{int(L.ARM[lv['armor']] * 100)}%")
    elif slot == "sight":
        out.append(f"Шанс крита {int(L.CRIT[lv['aim']] * 100)}%")
        if L.BSPD[lv["aim"]]:
            out.append(f"Скорость снарядов +{int(L.BSPD[lv['aim']] * 100)}%")
    elif slot == "pylon":
        tr = data.TRACK_BY_ID["special"]
        out.append("Без улучшений" if lv["special"] == 0 else tr["levels"][lv["special"] - 1])
    elif slot == "radio":
        from .game.loadout import STRIKES, STRIKE_DMG
        out.append(f"Авиаударов +{STRIKES[lv['strike']]}")
        if STRIKE_DMG[lv["strike"]] > 1:
            out.append(f"Урон авиаудара +{int((STRIKE_DMG[lv['strike']] - 1) * 100)}%")
    return out


# Опыт самолёта за вылет, доля в свободный опыт и курс перевода с элитных машин.
PLANE_XP_MULT = 1.5  # опыт самолёта = опыт пилота × множитель
FREE_SHARE = 0.05
CONVERT_CHUNK = 1000
CONVERT_RATE = 3  # монет за единицу опыта
