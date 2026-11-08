"""Окраски самолётов: камуфляжи театров и исторические ливреи асов.

unlock: ("coins", цена) | ("stars", глава, звёзд) | ("ach", id достижения)
"""
from .gfx.plane_specs import (RAF_GREEN, RAF_EARTH, RAF_GREY, SKY, OLIVE, METAL, VVS_GREY, VVS_GREY2,
                              VVS_GREEN, BLACKGREEN)

SAND = (196, 164, 110)
BROWN = (128, 96, 62)
WHITE = (222, 224, 220)
NIGHT = (40, 42, 48)
RED = (196, 36, 32)
BLUE = (40, 70, 160)
YEL = (220, 186, 50)

DESERT = dict(col=SAND, col2=BROWN, camo="blotch", band=None, invasion=False)
WINTER = dict(col=WHITE, col2=(120, 124, 116), camo="winter", band=None, invasion=False)
NIGHTF = dict(col=NIGHT, col2=(60, 62, 70), camo="mottle", band=None, invasion=False, spinner=(30, 30, 30))


def S(sid, name, desc, unlock, **ov):
    return dict(id=sid, name=name, desc=desc, unlock=unlock, ov=ov)


SKINS = {
    "hurricane": [
        S("night", "Ночной охотник", "Чёрная окраска ночных истребителей 1941 года.", ("coins", 3000), **NIGHTF),
        S("desert", "Западная пустыня", "Тропический вариант с пылевым фильтром.", ("stars", 3, 6), **DESERT),
        S("303", "303-я эскадрилья", "Польские пилоты — самые результативные в Битве за Британию.",
          ("ach", "kill300"), nose=(220, 220, 220), nose_t=0.08, nose_pattern="checker", nose2=RED, band=RED),
    ],
    "p40": [
        S("tiger", "«Летающие тигры»", "Акулья пасть и камуфляж добровольцев в Китае.", ("stars", 3, 9),
          col=BROWN, col2=RAF_GREEN, camo="blotch", nose=RED, nose_t=0.1, nose_pattern="checker", nose2=WHITE),
        S("arctic", "Арктика", "Зимний камуфляж аляскинских эскадрилий.", ("coins", 4000), **WINTER),
    ],
    "yak3": [
        S("winter", "Зимний", "Белая смываемая краска зимы 1944-го.", ("coins", 4000), **WINTER),
        S("nn", "«Нормандия — Неман»", "Французский полк на советском фронте: трёхцветный кок.",
          ("ach", "combo80"), spinner=BLUE, nose=(230, 230, 230), nose_t=0.05, nose_pattern="checker", nose2=BLUE,
          band=RED),
    ],
    "spitfire": [
        S("desert", "Мальта", "Средиземноморская окраска защитников Мальты.", ("stars", 3, 6), **DESERT),
        S("blue", "Фоторазведчик PR", "Голубая окраска высотного разведчика.", ("coins", 5000),
          col=(110, 140, 176), col2=(96, 124, 160), camo=None, band=None),
        S("jj", "Джонни Джонсон", "Лучший ас RAF в Европе, «полосы вторжения» 1944 года.", ("ach", "escort"),
          invasion=True, nose=(30, 30, 30), nose_t=0.04),
    ],
    "il2": [
        S("winter", "Зимний", "Белый камуфляж штурмовиков под Сталинградом.", ("stars", 2, 9), **WINTER),
        S("guard", "Гвардейский", "Красный нос и звёзды за уничтоженные танки.", ("ach", "ground500"),
          nose=RED, nose_t=0.12, band=RED, spinner=RED),
    ],
    "p47": [
        S("olive", "Оливковый", "Классическая окраска 1943 года.", ("coins", 5000), col=OLIVE, col2=(84, 88, 54),
          camo="blotch", invasion=False),
        S("hun", "«Охотник на гуннов»", "Ливрея аса 56-й группы: шахматный капот.", ("ach", "chapters"),
          nose=(230, 230, 230), nose_t=0.12, nose_pattern="checker", nose2=RED, invasion=False),
    ],
    "p38": [
        S("olive", "Оливковый", "Тихоокеанская окраска 1943 года.", ("coins", 6000), col=OLIVE, col2=(84, 88, 54),
          camo="blotch"),
        S("glacier", "«Ледяная девушка»", "Самолёт, найденный во льдах Гренландии.", ("stars", 4, 12),
          col=WHITE, col2=(150, 154, 150), camo="blotch", nose=RED, nose_t=0.06),
    ],
    "la7": [
        S("winter", "Зимний", "Белая окраска Ла-7 зимой 1945-го.", ("coins", 6000), **WINTER),
        S("kozhedub", "Иван Кожедуб", "Самолёт трижды Героя: белый нос, красный кок.", ("ach", "level25"),
          nose=(236, 236, 236), nose_t=0.1, spinner=RED, band=RED),
    ],
    "p51": [
        S("blue", "«Голубой нос»", "Ливрея 352-й истребительной группы.", ("stars", 4, 12), nose=BLUE, nose_t=0.12,
          spinner=BLUE, nose_pattern=None),
        S("redtail", "«Красные хвосты»", "Таскиги — красные хвосты, легенда эскорта.", ("ach", "boss8"),
          nose=RED, nose_t=0.1, spinner=RED, tail_col=RED, nose_pattern=None),
        S("olive", "Оливковый", "Камуфлированный Mustang ранних серий.", ("coins", 7000), col=OLIVE,
          col2=(84, 88, 54), camo="blotch", nose_pattern=None, nose=None),
    ],
    "mosquito": [
        S("night", "Ночной истребитель", "Матово-чёрный «Москит» ночных охотников.", ("coins", 8000), **NIGHTF),
        S("coastal", "Береговое командование", "Светлая окраска охотников за кораблями.", ("stars", 5, 9),
          col=(200, 204, 208), col2=(150, 156, 160), camo="blotch", band=None),
    ],
    "tempest": [
        S("desert", "Тропический", "Вариант для Ближнего Востока.", ("coins", 9000), **DESERT),
        S("diver", "Операция «Дайвер»", "Охотник за «Фау-1» с жёлтыми законцовками.", ("ach", "v1"),
          wingtip=YEL, spinner=YEL),
    ],
    "meteor": [
        S("camo", "Камуфляж 1945", "Боевая окраска эскадрильи 616.", ("coins", 12000), col=RAF_GREY, col2=RAF_GREEN,
          camo="blotch"),
        S("white", "Белый «Метеор»", "Белая окраска первых испытаний.", ("ach", "stars81"), col=(236, 236, 232),
          col2=(236, 236, 232), camo=None, band=None),
    ],
}


def skins_for(pid):
    return [S("default", "Стандартная", "Заводская окраска.", ("coins", 0))] + SKINS.get(pid, [])


def skin(pid, sid):
    for s in skins_for(pid):
        if s["id"] == sid:
            return s
    return skins_for(pid)[0]
