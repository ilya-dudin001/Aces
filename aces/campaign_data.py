"""Кампания: главы по театрам военных действий, миссии, ветвления, погода.

Типы миссий:
  assault   — прорыв: уничтожайте всё, в конце (опционально) босс
  escort    — сопровождение бомбардировщиков, нужно сберечь часть звена
  defense   — оборона объекта у нижнего края экрана
  intercept — перехват потока целей (бомбардировщики, транспорты, «Фау-1»)
  recon     — фоторазведка: пролететь над отмеченными целями
  hunt      — охота: уничтожить заданное число особых целей
"""

MISSION_TYPES = {
    "assault": dict(name="Штурм", icon="dmg", desc="Прорвитесь сквозь оборону и уничтожьте всё, что сможете."),
    "escort": dict(name="Эскорт", icon="wingman", desc="Сопроводите бомбардировщики. Сберегите хотя бы часть звена."),
    "defense": dict(name="Оборона", icon="armor", desc="Не дайте бомбардировщикам прорваться к объекту внизу."),
    "intercept": dict(name="Перехват", icon="aim", desc="Сбейте заданную долю целей, пока они не ушли."),
    "recon": dict(name="Разведка", icon="radar", desc="Пролетите над отмеченными целями и сфотографируйте их."),
    "hunt": dict(name="Охота", icon="ace", desc="Найдите и уничтожьте особые цели."),
}

WEATHER = {
    "clear": "Ясно", "cloudy": "Облачно", "rain": "Дождь", "snow": "Снегопад", "fog": "Туман",
    "storm": "Гроза, сильный ветер", "sand": "Песчаная буря",
}
TIMES = {"day": "День", "dawn": "Рассвет", "sunset": "Закат", "night": "Ночь"}


def M(mid, name, date, mtype, theme, *, air, ground, boss=None, weather="clear", time="day", theater=None,
      duration=120, density=1.0, reward=2000, pos=(0, 0), req=(), brief="", goal=None, allies=None,
      target=None):
    return dict(id=mid, name=name, date=date, type=mtype, theme=theme, air=air, ground=ground, boss=boss,
                weather=weather, time=time, theater=theater, duration=duration, density=density,
                reward=reward, pos=pos, req=list(req), brief=brief, goal=goal or {}, allies=allies,
                target=target)


CHAPTERS = [
    dict(id=1, name="Битва за Британию", years="1940", region=(70, 20, 150, 120), tier=0,
         desc="Лето 1940-го. Люфтваффе пытается завоевать господство над Англией. Каждый пилот на счету.",
         missions=[
             M("1-1", "Над Ла-Маншем", "Июль 1940", "assault", "channel", duration=100, density=0.7,
               reward=1800, pos=(150, 120),
               air=[("bf109", 6), ("ju87", 3), ("he111", 1)], ground=[("sboat", 3), ("cargo", 1)],
               brief="Первый боевой вылет. Немецкие пикировщики атакуют конвои в проливе — разгоните их."),
             M("1-2", "Конвой «Пикап»", "Июль 1940", "defense", "channel", weather="cloudy", duration=105,
               density=0.75, reward=2200, pos=(172, 110), req=["1-1"], goal=dict(base="convoy", hp=100),
               air=[("ju87", 6), ("bf109", 4), ("he111", 1)], ground=[("sboat", 2)],
               brief="Пикировщики идут на наш конвой. Ни один «Штука» не должен выйти на боевой курс."),
             M("1-3", "Радары побережья", "Август 1940", "hunt", "normandy", time="dawn", duration=110,
               density=0.75, reward=2300, pos=(178, 132), req=["1-1"], goal=dict(kind="radar", need=4, spawn=6),
               air=[("bf109", 5), ("bf110", 2)], ground=[("flak", 3), ("truck", 2), ("bunker", 1)],
               brief="Немецкие РЛС у Кале наводят бомбардировщики. На рассвете накройте антенны."),
             M("1-4", "Чёрный четверг", "Август 1940", "intercept", "normandy", weather="rain", duration=110,
               density=0.85, reward=2600, pos=(150, 95), req=["1-2", "1-3"],
               goal=dict(kind="bombers", need=0.7), air=[("bf109", 4), ("bf110", 2)], ground=[("flak", 1)],
               brief="Армада бомбардировщиков под дождём идёт на аэродромы. Сбейте не менее 70% из них."),
             M("1-5", "Орёл над Ла-Маншем", "Сентябрь 1940", "assault", "channel", weather="storm",
               duration=115, density=0.9, reward=3500, pos=(160, 125), req=["1-4"], boss="bv238",
               air=[("bf109", 6), ("ju87", 3), ("he111", 2)], ground=[("sboat", 3), ("cargo", 1)],
               brief="В шторм над проливом замечена гигантская летающая лодка — штаб воздушной армады."),
         ]),
    dict(id=2, name="Восточный фронт", years="1942–1943", region=(250, 60, 154, 110), tier=1,
         desc="Бескрайние степи и леса. Танковые клинья, ночные бомбардировщики и самая жестокая война в воздухе.",
         missions=[
             M("2-1", "Сталинградская степь", "Ноябрь 1942", "assault", "steppe", weather="cloudy",
               duration=115, density=0.95, reward=2900, pos=(390, 125),
               air=[("bf109", 5), ("ju87", 3), ("he111", 1)], ground=[("tank", 3), ("truck", 3), ("flak", 2)],
               brief="Окружение под Сталинградом. Бейте по колоннам, идущим на выручку 6-й армии."),
             M("2-2", "Ночные ведьмы", "Январь 1943", "recon", "steppe", time="night", duration=110,
               density=0.85, reward=3200, pos=(372, 108), req=["2-1"], goal=dict(need=5, spawn=6),
               air=[("bf110", 3), ("bf109", 3)], ground=[("flak", 3), ("truck", 2)],
               brief="Ночью сфотографируйте аэродромы противника. Прожекторы и зенитки начеку."),
             M("2-3", "Дорога жизни", "Февраль 1943", "defense", "winter", weather="snow", theater="winter",
               duration=115, density=0.95, reward=3300, pos=(330, 70), req=["2-1"],
               goal=dict(base="trucks", hp=100),
               air=[("ju87", 5), ("ju88", 2), ("bf109", 4)], ground=[("flak", 1)],
               brief="Колонна с продовольствием идёт по льду. Прикройте её от пикировщиков."),
             M("2-4", "Танковый клин", "Июль 1943", "hunt", "steppe", time="sunset", duration=120,
               density=1.0, reward=3600, pos=(382, 118), req=["2-2", "2-3"],
               goal=dict(kind="tiger", need=6, spawn=9),
               air=[("fw190", 4), ("ju87", 3)], ground=[("tank", 3), ("flak", 3), ("halftrack", 2)],
               brief="Новые «Тигры» прорывают оборону. На закате найдите и сожгите тяжёлые танки."),
             M("2-5", "Эшелоны на Курск", "Июль 1943", "hunt", "steppe", weather="rain", duration=120,
               density=1.0, reward=3700, pos=(396, 100), req=["2-2", "2-3"],
               goal=dict(kind="loco", need=3, spawn=5),
               air=[("fw190", 4), ("bf109", 3), ("bf110", 2)], ground=[("flak", 3), ("truck", 2)],
               brief="Подкрепления идут по железной дороге. Остановите паровозы — вагоны встанут сами."),
             M("2-6", "Огненная дуга", "Июль 1943", "assault", "steppe", duration=125, density=1.05,
               reward=4800, pos=(380, 112), req=["2-4", "2-5"], boss="maus",
               air=[("fw190", 5), ("bf109", 3), ("ju87", 3), ("bf110", 2)],
               ground=[("tank", 4), ("tiger", 2), ("flak", 3), ("truck", 3), ("bunker", 1)],
               brief="Разведка обнаружила секретный сверхтяжёлый танк. Уничтожьте его на поле боя."),
         ]),
    dict(id=3, name="Северная Африка", years="1941–1943", region=(150, 220, 200, 86), tier=2,
         desc="Раскалённые пески, бури и растянутые линии снабжения Африканского корпуса.",
         missions=[
             M("3-1", "Пески Тобрука", "Ноябрь 1941", "assault", "desert", theater="desert", duration=115,
               density=1.0, reward=3600, pos=(330, 284),
               air=[("bf109", 5), ("bf110", 3), ("ju87", 3)], ground=[("truck", 4), ("tank", 2), ("flak", 3)],
               brief="Осаждённый Тобрук ждёт помощи. Расчистите небо над крепостью."),
             M("3-2", "Воздушный мост", "Апрель 1943", "intercept", "desert", theater="desert", duration=115,
               density=1.0, reward=3900, pos=(300, 276), req=["3-1"], goal=dict(kind="transports", need=0.7),
               air=[("bf109", 4), ("bf110", 2)], ground=[("flak", 2)],
               brief="Транспорты Ju 52 везут топливо Роммелю. Сбейте не менее 70% колонны."),
             M("3-3", "Песчаная буря", "Март 1943", "escort", "desert", theater="desert", weather="sand",
               duration=115, density=1.0, reward=4000, pos=(352, 290), req=["3-1"],
               goal=dict(need=2), allies="b25",
               air=[("bf109", 5), ("bf110", 3), ("ju88", 1)], ground=[("flak", 3), ("truck", 2)],
               brief="Бомбардировщики B-25 идут на порт сквозь бурю. Без вас им не дойти."),
             M("3-4", "Склады Роммеля", "Октябрь 1942", "hunt", "desert", theater="desert", time="sunset",
               duration=120, density=1.05, reward=4300, pos=(318, 292), req=["3-2", "3-3"],
               goal=dict(kind="fuel", need=4, spawn=6),
               air=[("bf109", 4), ("ju87", 3), ("bf110", 2)], ground=[("flak", 3), ("tank", 2), ("truck", 3)],
               brief="Перед Эль-Аламейном лишите танки горючего: уничтожьте склады ГСМ."),
             M("3-5", "Гигант над пустыней", "Апрель 1943", "assault", "desert", theater="desert",
               duration=125, density=1.1, reward=5600, pos=(336, 280), req=["3-4"], boss="me323",
               air=[("bf109", 5), ("bf110", 3), ("ju87", 3), ("ju88", 1)],
               ground=[("truck", 4), ("tank", 2), ("flak", 3), ("fuel", 1)],
               brief="Последний воздушный мост в Тунис. Сбейте гигантский транспорт Me 323."),
         ]),
    dict(id=4, name="Западный фронт", years="1944", region=(140, 80, 140, 90), tier=3,
         desc="Высадка в Нормандии, «оружие возмездия» и Арденны. Решающий год войны.",
         missions=[
             M("4-1", "День «Д»", "6 июня 1944", "assault", "normandy", time="dawn", weather="cloudy",
               duration=120, density=1.1, reward=4500, pos=(176, 138),
               air=[("fw190", 5), ("bf109", 4)], ground=[("bunker", 3), ("flak", 3), ("tank", 2), ("truck", 2)],
               brief="Рассвет над пляжами. Подавите доты и зенитки до подхода десанта."),
             M("4-2", "Нормандская живая изгородь", "Июнь 1944", "assault", "normandy", duration=125,
               density=1.15, reward=5600, pos=(182, 134), req=["4-1"], boss="train",
               air=[("bf109", 5), ("fw190", 4), ("ju87", 2)],
               ground=[("truck", 4), ("tank", 3), ("flak", 2), ("halftrack", 2)],
               brief="Немцы подтягивают резервы по железной дороге. Остановите бронепоезд «Адлер»."),
             M("4-3", "«Фау» над Лондоном", "Июль 1944", "intercept", "normandy", weather="cloudy",
               duration=110, density=1.1, reward=5000, pos=(160, 118), req=["4-1"],
               goal=dict(kind="v1", need=0.75), air=[("fw190", 2)], ground=[("flak", 1)],
               brief="Самолёты-снаряды «Фау-1» летят на Лондон. Сбейте три четверти из них."),
             M("4-4", "Мост в Ремагене", "Март 1945", "defense", "industrial", weather="fog", duration=120,
               density=1.15, reward=5800, pos=(232, 112), req=["4-2", "4-3"], goal=dict(base="bridge", hp=100),
               air=[("ju87", 4), ("ju88", 3), ("me262", 2), ("fw190", 3)], ground=[("flak", 2)],
               brief="Единственный уцелевший мост через Рейн. Отбейте атаки бомбардировщиков в тумане."),
             M("4-5", "Арденнская метель", "Декабрь 1944", "assault", "winter", theater="winter",
               weather="snow", duration=125, density=1.2, reward=6600, pos=(218, 126), req=["4-2", "4-3"],
               boss="ju390",
               air=[("fw190", 5), ("bf109", 4), ("ju88", 2), ("me262", 1)],
               ground=[("tank", 3), ("tiger", 2), ("halftrack", 3), ("flak", 3)],
               brief="Погода прояснилась на час. Поддержите Бастонь и перехватите Ju 390."),
             M("4-6", "Ночь над Руром", "Март 1945", "assault", "industrial", theater="night", time="night",
               duration=130, density=1.25, reward=7600, pos=(240, 106), req=["4-4", "4-5"], boss="flaktower",
               air=[("me262", 3), ("fw190", 4), ("me163", 2), ("bf110", 2)],
               ground=[("factory", 2), ("flak", 4), ("hangar", 1), ("tiger", 1), ("loco", 1)],
               brief="Ночной налёт на заводы Рура. Подавите гигантскую зенитную башню."),
         ]),
    dict(id=5, name="Небо Рейха", years="1944–1945", region=(220, 20, 120, 110), tier=4,
         desc="Последние месяцы войны. Реактивные истребители, линкор во фьорде и штурм Берлина.",
         missions=[
             M("5-1", "Норвежские фьорды", "Ноябрь 1944", "assault", "fjord", weather="cloudy", duration=125,
               density=1.25, reward=7600, pos=(292, 42), boss="battleship",
               air=[("fw190", 4), ("bf110", 3), ("ju88", 2), ("bf109", 3)],
               ground=[("destroyer", 2), ("sboat", 3), ("flak", 2), ("cargo", 1)],
               brief="Линкор «Тирпиц» укрыт во фьорде. Прорвитесь через ПВО и отправьте его на дно."),
             M("5-2", "Большая неделя", "Февраль 1945", "escort", "industrial", weather="cloudy",
               duration=125, density=1.3, reward=8000, pos=(250, 98), req=["5-1"], goal=dict(need=2),
               allies="b17", air=[("fw190", 5), ("bf109", 4), ("me262", 2), ("me163", 1)],
               ground=[("flak", 4), ("factory", 1)],
               brief="«Летающие крепости» идут на авиазаводы. Реактивные перехватчики уже в воздухе."),
             M("5-3", "Охота на «Ласточек»", "Март 1945", "hunt", "industrial", duration=120, density=1.3,
               reward=8200, pos=(262, 110), req=["5-1"], goal=dict(kind="me262", need=8, spawn=12),
               air=[("fw190", 4), ("bf109", 3)], ground=[("flak", 4), ("hangar", 2)],
               brief="Me 262 уязвимы на взлёте и посадке. Сбейте восемь реактивных истребителей."),
             M("5-4", "Разведка Берлина", "Апрель 1945", "recon", "city", weather="fog", duration=115,
               density=1.3, reward=8400, pos=(282, 96), req=["5-2", "5-3"], goal=dict(need=5, spawn=6),
               air=[("me262", 3), ("fw190", 4), ("bf109", 3)], ground=[("flak", 4), ("bunker", 2)],
               brief="Перед штурмом нужны снимки укреплений. Туман скроет вас — и врага тоже."),
             M("5-5", "Последний бой: Берлин", "Апрель 1945", "assault", "city", time="sunset",
               duration=135, density=1.4, reward=11000, pos=(288, 100), req=["5-4"], boss="horten",
               air=[("me262", 4), ("fw190", 4), ("me163", 2), ("ju88", 1), ("bf109", 3)],
               ground=[("tiger", 2), ("flak", 4), ("bunker", 2), ("halftrack", 2)],
               brief="Над руинами Берлина поднимается последняя надежда рейха — реактивное крыло."),
         ]),
]

MISSIONS = []
MISSION_BY_ID = {}
for ch in CHAPTERS:
    for i, m in enumerate(ch["missions"]):
        m["chapter"] = ch["id"]
        m["index"] = len(MISSIONS)
        m["level"] = len(MISSIONS)  # для масштабирования сложности
        MISSIONS.append(m)
        MISSION_BY_ID[m["id"]] = m
CHAPTER_BY_ID = {c["id"]: c for c in CHAPTERS}


def chapter_final(ch):
    return ch["missions"][-1]["id"]


def mission_unlocked(save, mid):
    if save.d.get("sandbox"):
        return True
    m = MISSION_BY_ID[mid]
    ch = CHAPTER_BY_ID[m["chapter"]]
    if not chapter_unlocked(save, ch["id"]):
        return False
    if not m["req"]:
        return True
    return any(save.stars(r) > 0 for r in m["req"])


def chapter_unlocked(save, cid):
    if cid == 1 or save.d.get("sandbox"):
        return True
    prev = CHAPTER_BY_ID[cid - 1]
    return save.stars(chapter_final(prev)) > 0


def chapters_done(save):
    return sum(1 for c in CHAPTERS if save.stars(chapter_final(c)) > 0)


def chapter_stars(save, cid):
    return sum(save.stars(m["id"]) for m in CHAPTER_BY_ID[cid]["missions"])


def progress_level(save):
    """Сколько миссий пройдено всего (для открытия самолётов/деталей)."""
    return sum(1 for m in MISSIONS if save.stars(m["id"]) > 0)
