"""Игровые данные: самолёты, улучшения, модули, противники, миссии."""

# ------------------------------------------------------------------
# САМОЛЁТЫ ИГРОКА
# gun: mg — широкий веер пулемётов; cannon — тяжёлые пушки; mixed — пушка+пулемёты;
#      focus — сведённый огонь в одну точку; jet — скоростные снаряды
# special: bombs / rockets / cannon — вторичное оружие (усиливается веткой «Спецоружие»)
# ------------------------------------------------------------------
PLANES = [
    dict(id="hurricane", name="Hawker Hurricane Mk.I", short="HURRICANE", nation="Великобритания", tier=1,
         price=0, unlock=0, hp=100, speed=118, dmg=6.0, rof=9.0, gun="mg", special="cannon", slots=1, strikes=2,
         hitbox=4, trait="Надёжный", trait_desc="Ремкомплекты восстанавливают на 25% больше брони.",
         desc="Рабочая лошадка Битвы за Британию. Восемь пулемётов и прочный смешанный планер прощают ошибки "
              "новичкам."),
    dict(id="p40", name="Curtiss P-40 Warhawk", short="WARHAWK", nation="США", tier=1,
         price=3500, unlock=1, hp=125, speed=116, dmg=7.0, rof=8.0, gun="mg", special="bombs", slots=2, strikes=2,
         hitbox=4, trait="Ударный", trait_desc="Бомбы наносят на 30% больше урона.",
         desc="Тяжёлый и живучий истребитель-бомбардировщик. Шесть крупнокалиберных пулемётов и подвесная "
              "бомба для наземных целей."),
    dict(id="yak3", name="Яковлев Як-3", short="ЯК-3", nation="СССР", tier=2,
         price=6500, unlock=2, hp=85, speed=150, dmg=8.0, rof=9.0, gun="mixed", special="cannon", slots=2,
         strikes=2, hitbox=3, trait="Вёрткий", trait_desc="Площадь поражения меньше на 30%.",
         desc="Самый лёгкий и манёвренный истребитель войны. Пушка в развале цилиндров и два синхронных "
              "пулемёта."),
    dict(id="spitfire", name="Supermarine Spitfire Mk.IX", short="SPITFIRE", nation="Великобритания", tier=2,
         price=9000, unlock=2, hp=105, speed=140, dmg=8.0, rof=11.0, gun="mg", special="cannon", slots=2,
         strikes=2, hitbox=4, trait="Перехватчик", trait_desc="+20% урона по воздушным целям.",
         desc="Легендарное эллиптическое крыло и мотор Merlin. Отличный баланс скорости и огневой мощи."),
    dict(id="il2", name="Ильюшин Ил-2М", short="ИЛ-2", nation="СССР", tier=3,
         price=14000, unlock=3, hp=200, speed=98, dmg=9.0, rof=7.0, gun="mixed", special="rockets", slots=3,
         strikes=3, hitbox=5, trait="Летающий танк", trait_desc="Получаемый урон снижен на 25%.",
         desc="Бронированный штурмовик. Медленный, но выдерживает огонь зениток и несёт реактивные снаряды "
              "РС-82."),
    dict(id="p47", name="Republic P-47D Thunderbolt", short="THUNDERBOLT", nation="США", tier=3,
         price=20000, unlock=4, hp=165, speed=124, dmg=9.0, rof=12.0, gun="mg", special="rockets", slots=3,
         strikes=3, hitbox=5, trait="Кувалда", trait_desc="+25% урона по наземным целям.",
         desc="Восемь пулемётов .50 и огромный турбокомпрессорный мотор. «Кувшин» возвращается домой с любыми "
              "пробоинами."),
    dict(id="p38", name="Lockheed P-38J Lightning", short="LIGHTNING", nation="США", tier=4,
         price=26000, unlock=4, hp=140, speed=134, dmg=11.0, rof=10.0, gun="focus", special="bombs", slots=3,
         strikes=3, hitbox=5, trait="Сведённый огонь", trait_desc="Всё оружие в носу: плотный поток, +30% урона в "
                                                                   "центре.",
         desc="Двухбалочная «Молния». Вооружение собрано в носу — поток огня бьёт точно в одну точку."),
    dict(id="la7", name="Лавочкин Ла-7", short="ЛА-7", nation="СССР", tier=4,
         price=32000, unlock=5, hp=120, speed=155, dmg=13.0, rof=8.0, gun="cannon", special="cannon", slots=3,
         strikes=3, hitbox=4, trait="Пробивной", trait_desc="Пушечные снаряды пробивают первую цель насквозь.",
         desc="Самолёт асов. Три пушки Б-20 и мощный звездообразный мотор АШ-82ФН."),
    dict(id="p51", name="North American P-51D Mustang", short="MUSTANG", nation="США", tier=5,
         price=42000, unlock=6, hp=135, speed=160, dmg=10.0, rof=13.0, gun="mg", special="rockets", slots=3,
         strikes=3, hitbox=4, trait="Дальний эскорт", trait_desc="В бой всегда вылетает ведомый.",
         desc="Лучший эскортный истребитель. Каплевидный фонарь, ламинарное крыло и шесть «браунингов»."),
    dict(id="mosquito", name="de Havilland Mosquito FB.VI", short="MOSQUITO", nation="Великобритания", tier=5,
         price=52000, unlock=6, hp=150, speed=146, dmg=12.0, rof=10.0, gun="mixed", special="bombs", slots=4,
         strikes=4, hitbox=5, trait="Деревянное чудо", trait_desc="+1 авиаудар, авиаудары мощнее на 50%.",
         desc="Деревянный двухмоторный «Москит». Четыре пушки, четыре пулемёта и бомбовый отсек."),
    dict(id="tempest", name="Hawker Tempest V", short="TEMPEST", nation="Великобритания", tier=6,
         price=65000, unlock=7, hp=150, speed=165, dmg=15.0, rof=9.0, gun="cannon", special="rockets", slots=4,
         strikes=3, hitbox=4, trait="Охотник", trait_desc="+10% шанс крита, крит наносит тройной урон.",
         desc="Самый быстрый поршневой истребитель Британии на малых высотах. Сбивал даже реактивные Fau-1."),
    dict(id="meteor", name="Gloster Meteor F.3", short="METEOR", nation="Великобритания", tier=6,
         price=90000, unlock=8, hp=165, speed=176, dmg=14.0, rof=14.0, gun="jet", special="rockets", slots=4,
         strikes=4, hitbox=4, trait="Реактивный", trait_desc="Снаряды летят на 50% быстрее, нет отдачи манёвра.",
         desc="Первый реактивный истребитель союзников. Четыре пушки Hispano и невероятная скорость."),
]
PLANE_BY_ID = {p["id"]: p for p in PLANES}

SPECIAL_NAMES = {"bombs": "Бомбы", "rockets": "Ракеты РС", "cannon": "Курсовая пушка"}
GUN_NAMES = {"mg": "Пулемёты (веер)", "cannon": "Пушки", "mixed": "Пушка + пулемёты",
             "focus": "Сведённый огонь", "jet": "Реактивные пушки"}

# ------------------------------------------------------------------
# ВЕТКИ УЛУЧШЕНИЙ (у каждого самолёта свои уровни)
# ------------------------------------------------------------------
TRACKS = [
    dict(id="dmg", name="Калибр", icon="dmg", max=6, base=700,
         desc="Более тяжёлые пули и снаряды. Увеличивает урон основного оружия.",
         levels=["+15% урона", "+30% урона", "+45% урона", "+65% урона", "+85% урона", "+110% урона"]),
    dict(id="rof", name="Синхронизатор", icon="rof", max=6, base=650,
         desc="Доработка механизма синхронизации и подачи ленты. Растёт скорострельность.",
         levels=["+10% темпа", "+20% темпа", "+30% темпа", "+42% темпа", "+55% темпа", "+70% темпа"]),
    dict(id="pattern", name="Вооружение", icon="pattern", max=5, base=1200,
         desc="Дополнительные огневые точки в крыльях и фюзеляже. Больше потоков огня.",
         levels=["3 потока огня", "4 потока огня", "5 потоков, веер", "6 потоков, широкий веер",
                 "7 потоков + бортовые"]),
    dict(id="armor", name="Бронирование", icon="armor", max=6, base=600,
         desc="Бронеспинка, протектированные баки, усиленный набор. Увеличивает запас прочности.",
         levels=["+15% брони", "+30% брони", "+45% брони", "+65% брони", "+85% брони", "+110% брони"]),
    dict(id="engine", name="Двигатель", icon="engine", max=5, base=800,
         desc="Форсированный мотор и новый винт. Скорость и манёвренность.",
         levels=["+6% скорости", "+12% скорости", "+18% скорости", "+25% скорости", "+32% скорости"]),
    dict(id="special", name="Спецоружие", icon="special", max=5, base=1000,
         desc="Совершенствование вторичного оружия: чаще, больше, мощнее.",
         levels=["Ур.1: +25% мощности", "Ур.2: доп. заряд", "Ур.3: +50% темп", "Ур.4: двойной залп",
                 "Ур.5: тройной залп"]),
    dict(id="strike", name="Авиаудар", icon="strike", max=4, base=1500,
         desc="Вызов звена бомбардировщиков: уничтожает пули и бьёт по всем целям на экране.",
         levels=["+1 заряд", "+1 заряд, +25% урона", "+2 заряда", "+2 заряда, +60% урона"]),
    dict(id="aim", name="Прицел", icon="aim", max=5, base=900,
         desc="Коллиматорный и гироскопический прицелы. Критические попадания и скорость снарядов.",
         levels=["+4% крит", "+8% крит", "+12% крит, +10% скор.", "+16% крит, +15% скор.",
                 "+22% крит, +25% скор."]),
]
TRACK_BY_ID = {t["id"]: t for t in TRACKS}


def track_cost(track, plane, level):
    """Стоимость перехода на уровень level+1."""
    mult = 0.8 + 0.25 * plane["tier"]
    return int(round(track["base"] * mult * (1 + level * 0.6) ** 1.25 / 50) * 50)


# ------------------------------------------------------------------
# МОДУЛИ (покупаются один раз, ставятся в слоты самолёта)
# ------------------------------------------------------------------
MODULES = [
    # Атака
    dict(id="incendiary", cat="Атака", name="Зажигательные патроны", icon="incendiary", price=2500, unlock=1,
         desc="Попадания поджигают цель: 3 сек. горения по 20% урона пули в секунду."),
    dict(id="ap", cat="Атака", name="Бронебойные сердечники", icon="ap", price=3000, unlock=2,
         desc="+40% урона по танкам, кораблям, бункерам и бронированным частям боссов."),
    dict(id="explosive", cat="Атака", name="Разрывные снаряды", icon="explosive", price=5500, unlock=3,
         desc="20% пуль взрываются, нанося урон по площади вокруг цели."),
    dict(id="tailgun", cat="Атака", name="Хвостовой стрелок", icon="tailgun", price=4000, unlock=2,
         desc="Стрелок автоматически отстреливается по врагам позади и сбоку."),
    dict(id="rockets", cat="Атака", name="Подкрыльевые РС-82", icon="rockets", price=6000, unlock=3,
         desc="Каждые 2.5 сек. пуск пары самонаводящихся ракет по ближайшей цели."),
    dict(id="wingman", cat="Атака", name="Ведомый", icon="wingman", price=9000, unlock=4,
         desc="Ведомый истребитель прикрывает вас и стреляет вместе с вами. Неуязвим."),
    dict(id="ace", cat="Атака", name="Почерк аса", icon="ace", price=7000, unlock=5,
         desc="+30% урона по боссам и тяжёлым бомбардировщикам."),
    # Защита
    dict(id="glass", cat="Защита", name="Бронестекло", icon="glass", price=2000, unlock=0,
         desc="Получаемый урон снижен на 15%."),
    dict(id="repair", cat="Защита", name="Полевой ремонт", icon="repair", price=4500, unlock=2,
         desc="Если 3 сек. не получать урона, броня восстанавливается на 2% в секунду."),
    dict(id="extinguisher", cat="Защита", name="Система пожаротушения", icon="extinguisher", price=3500, unlock=3,
         desc="Один раз за вылет при броне ниже 25% мгновенно восстанавливает 35%."),
    dict(id="parachute", cat="Защита", name="Второй шанс", icon="parachute", price=8000, unlock=4,
         desc="Один раз за вылет при уничтожении самолёт возвращается в бой с 50% брони."),
    dict(id="medkit", cat="Защита", name="Механик в кабине", icon="medkit", price=2500, unlock=1,
         desc="Ремкомплекты восстанавливают вдвое больше брони."),
    dict(id="flaps", cat="Защита", name="Боевые закрылки", icon="flaps", price=5000, unlock=5,
         desc="Площадь поражения уменьшена на 25%, неуязвимость после попадания дольше."),
    # Тактика
    dict(id="radar", cat="Тактика", name="Бортовой радар", icon="radar", price=3000, unlock=2,
         desc="Предупреждает о подходе противника стрелками у края экрана. Вражеские пули медленнее на 10%."),
    dict(id="wep", cat="Тактика", name="Форсаж (W.E.P.)", icon="wep", price=4000, unlock=1,
         desc="Удерживайте SHIFT: +45% скорости. Шкала форсажа восстанавливается."),
    dict(id="bombbay", cat="Тактика", name="Доп. бомбоотсек", icon="bombbay", price=5000, unlock=3,
         desc="+1 заряд авиаудара в начале каждого вылета."),
    dict(id="magnet", cat="Тактика", name="Магнит трофеев", icon="magnet", price=2000, unlock=0,
         desc="Монеты и бонусы притягиваются к самолёту с большого расстояния."),
    dict(id="sync", cat="Тактика", name="Усиленные ленты", icon="sync", price=6000, unlock=4,
         desc="Бонусы «P» не теряются при попадании. Старт вылета с 1 уровнем усиления."),
    # Экономика
    dict(id="trophy", cat="Экономика", name="Трофейная команда", icon="trophy", price=4000, unlock=1,
         desc="+25% монет, подобранных в бою."),
    dict(id="press", cat="Экономика", name="Военный корреспондент", icon="press", price=5000, unlock=3,
         desc="+50% к награде за выполнение миссии."),
    dict(id="lucky", cat="Экономика", name="Счастливый клевер", icon="lucky", price=6000, unlock=5,
         desc="+35% шанс выпадения бонусов из сбитых врагов."),
    dict(id="supply", cat="Экономика", name="Сброс снабжения", icon="supply", price=7500, unlock=6,
         desc="Каждые 40 сек. с неба падает случайный бонус."),
]
MODULE_BY_ID = {m["id"]: m for m in MODULES}
MODULE_CATS = ["Атака", "Защита", "Тактика", "Экономика"]

# ------------------------------------------------------------------
# ПРОТИВНИКИ
# ------------------------------------------------------------------
AIR = {
    "bf109": dict(name="Bf 109G", hp=14, speed=95, score=100, coins=12, fire="aimed1", cd=(1.6, 2.6), r=10),
    "fw190": dict(name="Fw 190A", hp=28, speed=85, score=160, coins=20, fire="spread3", cd=(1.7, 2.5), r=11),
    "bf110": dict(name="Bf 110G", hp=55, speed=60, score=260, coins=40, fire="burst", cd=(2.0, 2.8), r=14),
    "ju87": dict(name="Ju 87 Stuka", hp=42, speed=55, score=220, coins=35, fire="fan5", cd=(2.4, 3.2), r=13),
    "he111": dict(name="He 111H", hp=150, speed=30, score=600, coins=110, fire="ring", cd=(2.6, 3.4), r=24,
                  heavy=True),
    "ju88": dict(name="Ju 88A", hp=115, speed=42, score=480, coins=90, fire="spread5", cd=(2.0, 2.8), r=20,
                 heavy=True),
    "me262": dict(name="Me 262", hp=60, speed=170, score=420, coins=70, fire="needles", cd=(0.9, 1.4), r=13),
    "me163": dict(name="Me 163 Komet", hp=24, speed=210, score=300, coins=50, fire=None, cd=(9, 9), r=9),
    "fw189": dict(name="Fw 189", hp=75, speed=50, score=320, coins=60, fire="ring8", cd=(2.4, 3.0), r=16),
}

GROUND = {
    "tank": dict(name="Танк Pz.IV", hp=42, score=200, coins=35, fire="shell", cd=(2.2, 3.0), r=9, armored=True),
    "tiger": dict(name="Танк «Тигр»", hp=120, score=500, coins=85, fire="shell3", cd=(2.4, 3.2), r=12,
                  armored=True),
    "truck": dict(name="Грузовик", hp=12, score=60, coins=25, fire=None, cd=(9, 9), r=7),
    "halftrack": dict(name="Бронетранспортёр", hp=24, score=120, coins=30, fire="aimed1", cd=(1.8, 2.6), r=8,
                      armored=True),
    "flak": dict(name="Зенитка Flak 38", hp=45, score=220, coins=45, fire="flak", cd=(1.6, 2.2), r=10),
    "bunker": dict(name="ДОТ", hp=95, score=320, coins=60, fire="spread5", cd=(2.4, 3.0), r=11, armored=True),
    "destroyer": dict(name="Эсминец", hp=280, score=900, coins=200, fire="ship", cd=(1.6, 2.2), r=12,
                      armored=True),
    "cargo": dict(name="Транспорт", hp=170, score=700, coins=260, fire=None, cd=(9, 9), r=12, armored=True),
    "sboat": dict(name="Торпедный катер", hp=32, score=200, coins=40, fire="aimed1", cd=(1.8, 2.4), r=7),
    "loco": dict(name="Паровоз", hp=90, score=400, coins=80, fire=None, cd=(9, 9), r=9, armored=True),
    "boxcar": dict(name="Вагон", hp=40, score=120, coins=50, fire=None, cd=(9, 9), r=9),
    "flakcar": dict(name="Зенитная платформа", hp=55, score=250, coins=50, fire="flak", cd=(1.6, 2.2), r=9),
    "factory": dict(name="Завод", hp=160, score=700, coins=150, fire=None, cd=(9, 9), r=20),
    "hangar": dict(name="Ангар", hp=110, score=450, coins=110, fire=None, cd=(9, 9), r=17),
    "fuel": dict(name="Склад ГСМ", hp=70, score=500, coins=120, fire=None, cd=(9, 9), r=13),
    "radar": dict(name="Радиолокатор", hp=60, score=400, coins=90, fire=None, cd=(9, 9), r=11),
}

# ------------------------------------------------------------------
# МИССИИ КАМПАНИИ
# ------------------------------------------------------------------
MISSIONS = [
    dict(id=1, name="Над Ла-Маншем", date="Август 1940", theme="channel", theater=None, duration=110,
         boss="bv238", reward=2000, music="battle", map_pos=(160, 120),
         brief="Немецкие бомбардировщики идут через пролив к портам Англии. Перехватите их над морем, пока они "
               "не достигли берега. По данным разведки, их сопровождает гигантская летающая лодка.",
         air=[("bf109", 6), ("ju87", 3), ("he111", 1)], ground=[("sboat", 3), ("cargo", 1)], density=0.75),
    dict(id=2, name="Нормандская живая изгородь", date="Июнь 1944", theme="normandy", theater=None, duration=130,
         boss="train", reward=3100, music="battle", map_pos=(178, 136),
         brief="Плацдарм высажен, но немцы подтягивают резервы по железной дороге. Расчистите дороги от колонн "
               "и остановите бронепоезд «Адлер».",
         air=[("bf109", 5), ("fw190", 4), ("ju87", 2)], ground=[("truck", 4), ("tank", 3), ("flak", 2),
                                                                 ("halftrack", 2)], density=0.9),
    dict(id=3, name="Пески Тобрука", date="Ноябрь 1941", theme="desert", theater="desert", duration=135,
         boss="me323", reward=4200, music="battle", map_pos=(330, 284),
         brief="Африканский корпус снабжается по воздуху гигантскими транспортами Me 323. Уничтожьте воздушный "
               "мост и колонны снабжения в пустыне.",
         air=[("bf109", 5), ("bf110", 3), ("ju87", 3), ("ju88", 1)], ground=[("truck", 4), ("tank", 2),
                                                                             ("flak", 3), ("fuel", 1)],
         density=1.0),
    dict(id=4, name="Огненная дуга", date="Июль 1943", theme="steppe", theater=None, duration=140,
         boss="maus", reward=5500, music="battle", map_pos=(380, 112),
         brief="Под Курском в бой идут новые тяжёлые танки. Штурмуйте колонны «Тигров» и найдите секретный "
               "сверхтяжёлый танк, замеченный разведкой.",
         air=[("fw190", 5), ("bf109", 3), ("ju87", 3), ("bf110", 2)], ground=[("tank", 4), ("tiger", 2),
                                                                              ("flak", 3), ("truck", 3),
                                                                              ("bunker", 1)], density=1.1),
    dict(id=5, name="Арденнская метель", date="Декабрь 1944", theme="winter", theater="winter", duration=140,
         boss="ju390", reward=6800, music="battle", map_pos=(216, 128),
         brief="Внезапное контрнаступление в Арденнах. Погода прояснилась — поддержите окружённых в Бастони и "
               "перехватите дальний бомбардировщик Ju 390.",
         air=[("fw190", 5), ("bf109", 4), ("ju88", 2), ("me262", 1)], ground=[("tank", 3), ("tiger", 2),
                                                                              ("halftrack", 3), ("flak", 3)],
         density=1.2),
    dict(id=6, name="Норвежские фьорды", date="Ноябрь 1944", theme="fjord", theater=None, duration=140,
         boss="battleship", reward=8300, music="battle", map_pos=(292, 42),
         brief="Линкор «Тирпиц» укрыт во фьорде под защитой зениток и истребителей. Прорвитесь через ПВО и "
               "отправьте «Одинокую королеву Севера» на дно.",
         air=[("fw190", 4), ("bf110", 3), ("ju88", 2), ("bf109", 3)], ground=[("destroyer", 2), ("sboat", 3),
                                                                              ("flak", 2), ("cargo", 1)],
         density=1.3),
    dict(id=7, name="Небо над Руром", date="Март 1945", theme="industrial", theater="night", duration=150,
         boss="flaktower", reward=10100, music="battle", map_pos=(240, 106),
         brief="Промышленное сердце рейха прикрыто сотнями зениток и реактивными перехватчиками. Уничтожьте "
               "заводы и подавите гигантскую зенитную башню.",
         air=[("me262", 3), ("fw190", 4), ("me163", 2), ("bf110", 2)], ground=[("factory", 2), ("flak", 4),
                                                                               ("hangar", 1), ("tiger", 1),
                                                                               ("loco", 1)], density=1.4),
    dict(id=8, name="Последний бой: Берлин", date="Апрель 1945", theme="city", theater=None, duration=160,
         boss="horten", reward=13000, music="battle", map_pos=(288, 100),
         brief="Финальный штурм. Над руинами Берлина поднимается последняя надежда рейха — реактивное летающее "
               "крыло. Сбейте его и закончите войну.",
         air=[("me262", 4), ("fw190", 4), ("me163", 2), ("ju88", 1), ("bf109", 3)],
         ground=[("tiger", 2), ("flak", 4), ("bunker", 2), ("halftrack", 2)], density=1.55),
]
MISSION_BY_ID = {m["id"]: m for m in MISSIONS}

BOSS_NAMES = {
    "bv238": "Летающая лодка BV 238",
    "train": "Бронепоезд «Адлер»",
    "me323": "Транспорт Me 323 «Гигант»",
    "maus": "Сверхтяжёлый танк «Маус»",
    "ju390": "Бомбардировщик Ju 390",
    "battleship": "Линкор «Тирпиц»",
    "flaktower": "Зенитная башня «Флактурм»",
    "horten": "Летающее крыло Ho 229-V",
}

DIFFICULTY = [
    dict(name="Новобранец", hp=0.75, bullet=0.85, fire=0.8, coins=0.85, dmg=0.7),
    dict(name="Пилот", hp=1.0, bullet=1.0, fire=1.0, coins=1.0, dmg=1.0),
    dict(name="Ас", hp=1.35, bullet=1.15, fire=1.25, coins=1.35, dmg=1.3),
]
