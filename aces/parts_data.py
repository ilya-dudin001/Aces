"""Оснащение самолёта: 9 категорий деталей с редкостью и уровнями.

Каждый самолёт держит по одной детали в каждой категории. Детали покупаются
один раз (общие для всех самолётов) и улучшаются до максимального уровня,
зависящего от редкости. Легендарные детали — только из трофейных ящиков
и за достижения.
"""

CATEGORIES = [
    dict(id="weapon", name="Оружие", icon="dmg", desc="Боеприпасы и патронные ленты основного вооружения."),
    dict(id="heavy", name="Тяжёлое вооружение", icon="rockets", desc="Подвесное и дополнительное оружие: ракеты, "
                                                                    "бомбы, пушки, стрелок."),
    dict(id="detect", name="Обнаружение", icon="radar", desc="Прицелы, радары и связь."),
    dict(id="stealth", name="Скрытность", icon="stealth", desc="Как поздно и как неточно противник реагирует на вас."),
    dict(id="fuel", name="Топливо", icon="fuel", desc="Запас и мощность форсажа (SHIFT)."),
    dict(id="engine", name="Двигатель", icon="engine", desc="Максимальная скорость и мощность."),
    dict(id="trans", name="Трансмиссия", icon="gear", desc="Отзывчивость управления, «бочка», синхронизация."),
    dict(id="flight", name="Лётные качества", icon="flaps", desc="Площадь поражения, уклонение и манёвр."),
    dict(id="armor", name="Бронирование", icon="armor", desc="Прочность, снижение урона и живучесть."),
]
CAT_BY_ID = {c["id"]: c for c in CATEGORIES}

RARITY = {
    "C": dict(name="Обычная", col=(196, 198, 196), max=3, up=700, sell=300, weight=50),
    "R": dict(name="Редкая", col=(96, 156, 236), max=4, up=1300, sell=700, weight=32),
    "E": dict(name="Эпическая", col=(190, 110, 230), max=5, up=2600, sell=1500, weight=14),
    "L": dict(name="Легендарная", col=(250, 160, 50), max=5, up=4500, sell=3000, weight=4),
}
RARITY_ORDER = ["C", "R", "E", "L"]


def P(pid, cat, name, rar, price, icon, eff, unlock=0, base=None, heavy=None, note=""):
    """eff — прибавка за уровень, base — постоянная часть."""
    return dict(id=pid, cat=cat, name=name, rarity=rar, price=price, icon=icon, eff=eff, base=base or {},
                unlock=unlock, heavy=heavy, note=note)


PARTS = [
    # --- Оружие ---
    P("w_std", "weapon", "Стандартная лента", "C", 0, "dmg", {"dmg_pct": 3}),
    P("w_tracer", "weapon", "Трассирующие патроны", "C", 1500, "rof", {"bullet_speed_pct": 6, "crit": 1}),
    P("w_ap", "weapon", "Бронебойные сердечники", "R", 4000, "ap", {"armor_pct": 12}, unlock=3),
    P("w_inc", "weapon", "Зажигательные патроны", "R", 4500, "incendiary", {"burn_pct": 6}, unlock=3,
      base={"burn_pct": 10}),
    P("w_he", "weapon", "Разрывные снаряды", "E", 9000, "explosive", {"explosive": 4}, unlock=10,
      base={"explosive": 8}),
    P("w_mine", "weapon", "Мина-снаряды", "L", 0, "explosive",
      {"dmg_pct": 6, "explosive": 4, "pierce": 3}),
    # --- Тяжёлое вооружение ---
    P("h_rs82", "heavy", "Ракеты РС-82", "C", 2500, "rockets", {"heavy_pow": 15}, heavy="rockets"),
    P("h_tail", "heavy", "Хвостовой стрелок", "C", 3000, "tailgun", {"heavy_pow": 12}, heavy="tailgun"),
    P("h_fab", "heavy", "Бомбы ФАБ-100", "R", 4500, "bombbay", {"heavy_pow": 15}, unlock=4, heavy="bombs"),
    P("h_37", "heavy", "Пушка 37 мм", "R", 6000, "cannon37", {"heavy_pow": 15}, unlock=6, heavy="cannon37"),
    P("h_ptab", "heavy", "Кассеты ПТАБ", "E", 11000, "cluster", {"heavy_pow": 15}, unlock=11, heavy="cluster"),
    P("h_hvar", "heavy", "Ракеты HVAR", "E", 12000, "rockets", {"heavy_pow": 15}, unlock=14, heavy="hvar"),
    P("h_napalm", "heavy", "Напалмовые баки", "L", 0, "incendiary", {"heavy_pow": 18}, heavy="napalm"),
    # --- Обнаружение ---
    P("d_binoc", "detect", "Бинокль наблюдателя", "C", 1200, "binoc", {"crit": 1}, base={"hpbars": 1}),
    P("d_radio", "detect", "Радиостанция", "C", 2500, "radio", {"supply_cut": 6}, base={"supply": 60}),
    P("d_reflex", "detect", "Коллиматорный прицел", "R", 4000, "aim", {"crit": 2}, unlock=3),
    P("d_radar", "detect", "Бортовой радар", "E", 9000, "radar", {"ebullet_pct": -3}, unlock=9,
      base={"warn": 1, "vision": 1, "hpbars": 1}),
    P("d_gyro", "detect", "Гироприцел K-14", "L", 0, "gyro", {"crit": 3, "homing": 1},
      base={"homing": 1, "hpbars": 1}),
    # --- Скрытность ---
    P("s_damper", "stealth", "Пламегасители", "C", 1500, "damper", {"first_delay": 0.3, "beam_resist": 15}),
    P("s_sky", "stealth", "Камуфляж «Небо»", "R", 4000, "stealth", {"aim_noise": 0.035}, unlock=4),
    P("s_quiet", "stealth", "Малошумный винт", "R", 4500, "quiet", {"first_delay": 0.4, "efire_pct": -3}, unlock=5),
    P("s_jammer", "stealth", "Постановщик помех", "E", 10000, "jammer", {"jam": 3}, unlock=12),
    P("s_night", "stealth", "Ночной охотник", "L", 0, "night", {"night_pct": 6, "aim_noise": 0.03},
      base={"beam_resist": 100}),
    # --- Топливо ---
    P("f_b78", "fuel", "Бензин Б-78", "C", 0, "fuel", {"wep_cap": 5}),
    P("f_drop", "fuel", "Подвесные баки", "C", 2000, "droptank", {"wep_cap": 15}),
    P("f_100", "fuel", "Октан 100/150", "R", 3500, "fuel", {"wep_speed": 5, "wep_regen": 8}, unlock=3),
    P("f_self", "fuel", "Протектированные баки", "R", 4500, "extinguisher", {"extinguish": 5}, unlock=5,
      base={"extinguish": 10}),
    P("f_mw50", "fuel", "Впрыск MW-50", "E", 9500, "wep", {"wep_speed": 8}, unlock=10, base={"wep_repair": 1}),
    P("f_gm1", "fuel", "Закись азота GM-1", "L", 0, "wep", {"speed_pct": 4, "wep_cap": 10, "wep_regen": 10}),
    # --- Двигатель ---
    P("e_overhaul", "engine", "Капремонт мотора", "C", 0, "engine", {"speed_pct": 2}),
    P("e_2stage", "engine", "Двухступенчатый нагнетатель", "R", 4000, "engine", {"speed_pct": 3, "rof_pct": 2},
      unlock=3),
    P("e_boost", "engine", "Форсированный мотор", "R", 5000, "engine", {"speed_pct": 4, "accel_pct": 5}, unlock=5),
    P("e_turbo", "engine", "Турбокомпрессор", "E", 10000, "turbo", {"speed_pct": 4, "hp_pct": 4}, unlock=11),
    P("e_griffon", "engine", "Мотор «Гриффон»", "L", 0, "engine", {"speed_pct": 5, "rof_pct": 3}),
    # --- Трансмиссия ---
    P("t_gear", "trans", "Редуктор", "C", 1500, "gear", {"accel_pct": 15}),
    P("t_pitch", "trans", "Автомат шага винта", "R", 4000, "prop", {"accel_pct": 12, "roll_cd": -6}, unlock=3),
    P("t_sync", "trans", "Синхронизатор Mk.II", "R", 4500, "sync", {"rof_pct": 4}, unlock=5),
    P("t_contra", "trans", "Соосные винты", "E", 10000, "prop", {"accel_pct": 25, "rof_pct": 2}, unlock=12),
    P("t_ace", "trans", "Трансмиссия аса", "L", 0, "gear", {"accel_pct": 20, "roll_cd": -10, "rof_pct": 3}),
    # --- Лётные качества ---
    P("fl_trim", "flight", "Триммеры", "C", 1500, "flaps", {"hitbox_pct": -4}),
    P("fl_flaps", "flight", "Боевые закрылки", "R", 4500, "flaps", {"hitbox_pct": -6, "invuln": 0.15}, unlock=4),
    P("fl_ail", "flight", "Усиленные элероны", "R", 4500, "roll", {"dodge": 2, "roll_cd": -5}, unlock=6),
    P("fl_lam", "flight", "Ламинарное крыло", "E", 9500, "wing", {"speed_pct": 3, "dodge": 2}, unlock=12),
    P("fl_aero", "flight", "Школа высшего пилотажа", "L", 0, "roll", {"roll_cd": -12, "dodge": 3}),
    # --- Бронирование ---
    P("a_back", "armor", "Бронеспинка", "C", 0, "armor", {"hp_pct": 5}),
    P("a_glass", "armor", "Бронестекло", "C", 2000, "glass", {"taken_pct": -3}),
    P("a_repair", "armor", "Полевой ремонт", "R", 5000, "repair", {"regen": 0.5}, unlock=4),
    P("a_capsule", "armor", "Бронекапсула", "E", 11000, "capsule", {"hp_pct": 6, "taken_pct": -3}, unlock=11,
      base={"speed_pct": -5}),
    P("a_chance", "armor", "Второй шанс", "L", 0, "parachute", {"revive": 5}, base={"revive": 30}),
]
PART_BY_ID = {p["id"]: p for p in PARTS}
STARTER = {"weapon": "w_std", "fuel": "f_b78", "engine": "e_overhaul", "armor": "a_back"}

STAT_TEXT = {
    "dmg_pct": "Урон {:+g}%", "rof_pct": "Скорострельность {:+g}%", "speed_pct": "Скорость {:+g}%",
    "hp_pct": "Броня {:+g}%", "taken_pct": "Получаемый урон {:+g}%", "crit": "Шанс крита {:+g}%",
    "bullet_speed_pct": "Скорость снарядов {:+g}%", "armor_pct": "Урон по бронецелям {:+g}%",
    "burn_pct": "Поджог: {:g}% урона/сек", "explosive": "Разрыв: шанс {:g}%", "pierce": "Пробитие: шанс {:g}%",
    "heavy_pow": "Мощность {:+g}%", "hpbars": "Показ прочности целей", "supply": "Сброс снабжения: каждые {:g} с",
    "supply_cut": "Снабжение чаще на {:g} с", "ebullet_pct": "Скорость вражеских пуль {:+g}%",
    "warn": "Предупреждение о подлёте", "vision": "Видимость в тумане и ночью", "homing": "Подводка пуль ×{:g}",
    "first_delay": "Задержка первого выстрела врага {:+g} с", "beam_resist": "Защита от прожекторов {:g}%",
    "aim_noise": "Разброс вражеского прицела {:+g}", "efire_pct": "Темп огня врага {:+g}%",
    "jam": "Подавление вражеских выстрелов {:g}%", "night_pct": "Урон ночью {:+g}%",
    "wep_cap": "Запас форсажа {:+g}%", "wep_speed": "Скорость форсажа {:+g}%", "wep_regen": "Восст. форсажа {:+g}%",
    "extinguish": "Тушение пожара: +{:g}% брони (1 раз)", "wep_repair": "Ремонт во время форсажа",
    "accel_pct": "Отзывчивость {:+g}%", "roll_cd": "Перезарядка «бочки» {:+g}%", "hitbox_pct": "Площадь поражения {:+g}%",
    "invuln": "Неуязвимость после попадания {:+g} с", "dodge": "Уклонение {:g}%", "regen": "Ремонт {:g}%/с вне боя",
    "revive": "Второй шанс: {:g}% брони",
}

HEAVY_TEXT = {
    "rockets": "Пара самонаводящихся ракет каждые 2.6 с.",
    "tailgun": "Стрелок автоматически бьёт по врагам позади и сбоку.",
    "bombs": "Бомба по наземным целям каждые 2.2 с.",
    "cannon37": "Бронебойный снаряд 37 мм каждые 1.6 с, пробивает цели.",
    "cluster": "Кассета из 8 противотанковых бомб каждые 3 с.",
    "hvar": "Две тяжёлые ракеты с мощной подводкой каждые 2.4 с.",
    "napalm": "Огненный ковёр, сжигающий наземные цели, каждые 3.5 с.",
}


def max_level(part):
    return RARITY[part["rarity"]]["max"]


def part_stats(part, level):
    out = dict(part["base"])
    for k, v in part["eff"].items():
        out[k] = out.get(k, 0) + v * level
    return out


def describe(part, level):
    lines = []
    if part["heavy"]:
        lines.append(HEAVY_TEXT[part["heavy"]])
    for k, v in part_stats(part, level).items():
        t = STAT_TEXT.get(k, k)
        if "{" in t:
            v = round(v, 3)
            lines.append(t.format(v))
        else:
            lines.append(t)
    return lines


def upgrade_cost(part, level):
    """Цена перехода с level на level+1."""
    return int(RARITY[part["rarity"]]["up"] * level * (1 + 0.15 * level) / 50) * 50
