"""Пилот: опыт, уровни, дерево перков и достижения."""

MAX_LEVEL = 40


def xp_for_level(level):
    """Опыт, нужный для перехода с level на level+1."""
    return 300 + 140 * level


def level_from_xp(xp):
    lv, need = 1, xp_for_level(1)
    while xp >= need and lv < MAX_LEVEL:
        xp -= need
        lv += 1
        need = xp_for_level(lv)
    return lv, xp, need


BRANCHES = [
    dict(id="gun", name="Стрелок", col=(220, 80, 60), desc="Урон, криты, комбо и бой с крупными целями."),
    dict(id="surv", name="Выживание", col=(90, 150, 230), desc="Прочность, уклонение и спасение в критической ситуации."),
    dict(id="tac", name="Тактик", col=(240, 200, 70), desc="Трофеи, снабжение, авиаудары и ведомые."),
]


def K(pid, branch, row, name, icon, ranks, desc):
    """ranks — список прибавок за каждый ранг (накопительно)."""
    return dict(id=pid, branch=branch, row=row, name=name, icon=icon, ranks=ranks, desc=desc)


PERKS = [
    K("p_aim", "gun", 0, "Меткость", "aim", [{"crit": 2}] * 3, "+2% шанс крита за ранг."),
    K("p_fire", "gun", 1, "Огневой вал", "dmg", [{"dmg_pct": 4}] * 3, "+4% урона основного оружия за ранг."),
    K("p_bomber", "gun", 2, "Гроза бомбардировщиков", "explosive", [{"big_pct": 8}] * 3,
      "+8% урона по тяжёлым самолётам и крупной технике за ранг."),
    K("p_combo", "gun", 3, "Серия", "rof", [{"combo_window": 0.3}] * 3, "Окно комбо дольше на 0.3 с за ранг."),
    K("p_ace", "gun", 4, "Почерк аса", "ace", [{"boss_pct": 8}] * 3, "+8% урона по боссам за ранг."),
    K("p_power", "gun", 5, "Шквал огня", "pattern", [{"power_start": 1}, {"dmg_pct": 6}, {"power_max": 1}],
      "1: старт с усилением «P». 2: +6% урона. 3: максимум усиления +1."),

    K("p_tough", "surv", 0, "Крепкий", "armor", [{"hp_pct": 5}] * 3, "+5% брони за ранг."),
    K("p_dodge", "surv", 1, "Уклонение", "roll", [{"dodge": 2}] * 3, "2% шанс избежать попадания за ранг."),
    K("p_mech", "surv", 2, "Механик", "medkit", [{"repair_pct": 25}] * 3, "Ремкомплекты чинят на 25% больше за ранг."),
    K("p_cool", "surv", 3, "Хладнокровие", "glass", [{"invuln": 0.2}] * 3,
      "Неуязвимость после попадания +0.2 с за ранг."),
    K("p_ext", "surv", 4, "Пожарный", "extinguisher", [{"extinguish": 12}] * 3,
      "Один раз за вылет при броне < 25% восстанавливает 12% за ранг."),
    K("p_shield", "surv", 5, "Ангел-хранитель", "shield", [{"shield": 1}, {"shield_cd": -15}, {"shield_cd": -15}],
      "1: щит поглощает одно попадание (восстанавливается за 55 с). 2–3: восстановление на 15 с быстрее."),

    K("p_trophy", "tac", 0, "Трофеи", "trophy", [{"coin_pct": 6}] * 3, "+6% монет за ранг."),
    K("p_luck", "tac", 1, "Удача", "lucky", [{"drop_pct": 12}] * 3, "+12% шанс бонусов и ящиков за ранг."),
    K("p_magnet", "tac", 2, "Магнит трофеев", "magnet", [{"magnet": 30}] * 3, "Радиус сбора +30 за ранг."),
    K("p_supply", "tac", 3, "Снабжение", "supply", [{"supply": 60}, {"supply_cut": 15}, {"supply_cut": 10}],
      "1: сброс бонуса каждые 60 с. 2–3: чаще на 15 / 10 с."),
    K("p_strike", "tac", 4, "Командир звена", "strike", [{"strikes": 1}, {"strike_pct": 25}, {"strikes": 1}],
      "1 и 3: +1 авиаудар. 2: авиаудары мощнее на 25%."),
    K("p_wing", "tac", 5, "Ведомые", "wingman", [{"wingman": 1}, {"wing_pct": 50}, {"wingman": 1}],
      "1: ведомый. 2: ведомые стреляют на 50% сильнее. 3: второй ведомый."),
]
PERK_BY_ID = {p["id"]: p for p in PERKS}


def row_requirement(row):
    """Сколько очков нужно вложить в ветку, чтобы открыть ряд."""
    return [0, 2, 4, 6, 9, 12][row]


def perk_stats(ranks_by_id):
    out = {}
    for pid, r in ranks_by_id.items():
        p = PERK_BY_ID.get(pid)
        if not p:
            continue
        for i in range(min(r, len(p["ranks"]))):
            for k, v in p["ranks"][i].items():
                if k == "supply" and "supply" in out:
                    out[k] = min(out[k], v)
                else:
                    out[k] = out.get(k, 0) + v
    return out


# ------------------------------------------------------------------
# ДОСТИЖЕНИЯ: условие — функция от сохранения; награда — монеты/скин/деталь
# ------------------------------------------------------------------
def _st(k):
    return lambda sv: sv.d["stats"].get(k, 0)


ACHIEVEMENTS = [
    dict(id="kill50", name="Первые победы", desc="Сбейте 50 самолётов.", stat="air", goal=50, reward=("coins", 2000)),
    dict(id="kill300", name="Ас", desc="Сбейте 300 самолётов.", stat="air", goal=300, reward=("skin", "hurricane:303")),
    dict(id="kill1000", name="Ас асов", desc="Сбейте 1000 самолётов.", stat="air", goal=1000,
         reward=("part", "e_griffon")),
    dict(id="ground100", name="Штурмовик", desc="Уничтожьте 100 наземных целей.", stat="ground", goal=100,
         reward=("coins", 3000)),
    dict(id="ground500", name="Гроза танков", desc="Уничтожьте 500 наземных целей.", stat="ground", goal=500,
         reward=("skin", "il2:guard")),
    dict(id="boss3", name="Охотник за гигантами", desc="Победите 3 боссов.", stat="bosses", goal=3,
         reward=("part", "w_mine")),
    dict(id="boss8", name="Истребитель чудовищ", desc="Победите 8 боссов.", stat="bosses", goal=8,
         reward=("skin", "p51:redtail")),
    dict(id="combo40", name="Серия", desc="Наберите комбо 40.", stat="best_combo", goal=40, reward=("coins", 3000)),
    dict(id="combo80", name="Неудержимый", desc="Наберите комбо 80.", stat="best_combo", goal=80,
         reward=("skin", "yak3:nn")),
    dict(id="flawless", name="Без единой царапины", desc="Выиграйте миссию, не получив урона.", stat="flawless",
         goal=1, reward=("part", "fl_aero")),
    dict(id="escort", name="Ангел-хранитель", desc="Сохраните всех бомбардировщиков в эскорте.",
         stat="escort_full", goal=1, reward=("skin", "spitfire:jj")),
    dict(id="photo", name="Фоторепортёр", desc="Сделайте 25 разведывательных снимков.", stat="photos", goal=25,
         reward=("part", "s_night")),
    dict(id="v1", name="Щит Лондона", desc="Сбейте 40 самолётов-снарядов «Фау-1».", stat="v1", goal=40,
         reward=("skin", "tempest:diver")),
    dict(id="stars30", name="Отличник", desc="Соберите 30 звёзд кампании.", stat="stars", goal=30,
         reward=("part", "t_ace")),
    dict(id="stars60", name="Легенда эскадрильи", desc="Соберите 60 звёзд кампании.", stat="stars", goal=60,
         reward=("part", "a_chance")),
    dict(id="stars81", name="Безупречная кампания", desc="Соберите все 81 звезду.", stat="stars", goal=81,
         reward=("skin", "meteor:white")),
    dict(id="parts15", name="Коллекционер", desc="Соберите 15 деталей оснащения.", stat="parts", goal=15,
         reward=("part", "f_gm1")),
    dict(id="parts35", name="Главный инженер", desc="Соберите 35 деталей оснащения.", stat="parts", goal=35,
         reward=("part", "h_napalm")),
    dict(id="level10", name="Капитан", desc="Достигните 10 уровня пилота.", stat="level", goal=10,
         reward=("part", "d_gyro")),
    dict(id="level25", name="Полковник", desc="Достигните 25 уровня пилота.", stat="level", goal=25,
         reward=("skin", "la7:kozhedub")),
    dict(id="planes6", name="Своя эскадрилья", desc="Купите 6 самолётов.", stat="planes", goal=6,
         reward=("coins", 8000)),
    dict(id="chapters", name="Победа!", desc="Пройдите все 5 глав кампании.", stat="chapters", goal=5,
         reward=("skin", "p47:hun")),
]
ACH_BY_ID = {a["id"]: a for a in ACHIEVEMENTS}
