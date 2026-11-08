"""Пиксельные иконки 16×16 для улучшений, модулей и интерфейса."""
import math
import pygame

from .ground import Canvas, OUT
from ..util import shade

BRASS = (214, 170, 70)
COPPER = (196, 104, 56)
STEEL = (170, 176, 186)
DSTEEL = (96, 102, 112)
RED = (210, 52, 44)
GREEN = (84, 176, 76)
BLUE = (70, 130, 220)
YEL = (250, 210, 70)
ORANGE = (244, 140, 44)
WHITE = (240, 240, 236)
DARK = (54, 56, 60)
BROWN = (130, 90, 56)
CYAN = (110, 210, 230)


def poly(cv, pts, c, light=True):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        for x in range(int(min(xs)), int(max(xs)) + 1):
            px, py = x + 0.5, y + 0.5
            inside = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-9) + xi:
                    inside = not inside
                j = i
            if inside:
                f = 1.0
                if light:
                    f = 1.18 - ((x - min(xs)) / max(1, max(xs) - min(xs))) * 0.4
                cv.set(x, y, shade(c, f))


def thick(cv, x0, y0, x1, y1, c, w=1):
    for o in range(w):
        cv.line(x0 + o, y0, x1 + o, y1, c)


def shell(cv, x, y, h=11, tip=COPPER):
    for yy in range(y + 4, y + h):
        for xx in range(x, x + 4):
            cv.set(xx, yy, shade(BRASS, 1.25 if xx == x else (0.75 if xx == x + 3 else 1)))
    cv.rect(x, y + h - 2, 4, 1, shade(BRASS, 0.6))
    for i, (wd, off) in enumerate(((2, 1), (4, 0), (4, 0), (4, 0))):
        for xx in range(x + off, x + off + wd):
            cv.set(xx, y + i, shade(tip, 1.3 if xx == x + off else 0.95))


def bomb(cv, x, y, s=1.0, col=(90, 98, 86)):
    cv.disc(x + 3, y + 5, 3.2 * s, col)
    cv.rect(x + 1, y + 5, 5, int(4 * s), col)
    cv.disc(x + 3, y + 9 * s, 2.6 * s, col)
    cv.rect(x, y + int(11 * s), 7, 2, DARK)
    cv.rect(x + 3, y + int(10 * s), 1, 3, DARK)
    cv.set(x + 2, y + 3, shade(col, 1.6))
    cv.rect(x + 1, y + 7, 5, 1, YEL)


def rocket(cv, x, y, col=STEEL):
    cv.rect(x + 1, y + 2, 3, 9, col)
    for yy in range(y + 2, y + 11):
        cv.set(x + 1, yy, shade(col, 1.3))
        cv.set(x + 3, yy, shade(col, 0.7))
    cv.rect(x + 1, y + 1, 3, 1, RED)
    cv.set(x + 2, y, RED)
    cv.rect(x, y + 9, 1, 3, DARK)
    cv.rect(x + 4, y + 9, 1, 3, DARK)
    cv.set(x + 2, y + 11, YEL)
    cv.set(x + 2, y + 12, ORANGE)


def plane(cv, x, y, col=STEEL):
    cv.rect(x + 6, y, 2, 12, col)
    poly(cv, [(x, y + 4), (x + 14, y + 4), (x + 13, y + 7), (x + 1, y + 7)], col)
    poly(cv, [(x + 4, y + 10), (x + 10, y + 10), (x + 10, y + 12), (x + 4, y + 12)], col)
    cv.rect(x + 6, y + 3, 2, 2, BLUE)
    cv.rect(x + 5, y - 1, 4, 1, DARK)


def _icon(fn):
    cv = Canvas(16, 16)
    fn(cv)
    cv.outline()
    return cv.surface()


# ---------------- Улучшения ----------------

def i_dmg(cv):
    shell(cv, 2, 2, 12)
    shell(cv, 9, 4, 10, tip=(150, 150, 160))


def i_rof(cv):
    for k in range(3):
        shell(cv, 1 + k * 5, 1 + k * 2, 9)
    for k in range(3):
        cv.line(2 + k * 5, 14, 3 + k * 5, 14, WHITE)


def i_pattern(cv):
    for ang in (-50, -25, 0, 25, 50):
        a = math.radians(ang - 90)
        x1, y1 = 8 + math.cos(a) * 7, 13 + math.sin(a) * 9
        cv.line(8, 13, x1, y1, YEL)
        cv.set(round(x1), round(y1), WHITE)
    cv.disc(8, 13, 2, ORANGE)


def i_armor(cv):
    poly(cv, [(2, 2), (14, 2), (14, 8), (8, 15), (2, 8)], STEEL)
    poly(cv, [(4, 4), (8, 4), (8, 12), (4, 8)], shade(STEEL, 1.2), light=False)
    for (x, y) in ((3, 3), (12, 3), (12, 8), (3, 8), (8, 13)):
        cv.set(x, y, DSTEEL)


def i_engine(cv):
    cv.disc(8, 8, 6.5, DSTEEL)
    for k in range(7):
        a = k / 7 * math.pi * 2
        cv.disc(8 + math.cos(a) * 4.6, 8 + math.sin(a) * 4.6, 1.6, STEEL)
    cv.disc(8, 8, 2.2, (60, 62, 66))
    cv.set(7, 7, WHITE)


def i_special(cv):
    rocket(cv, 2, 1)
    rocket(cv, 9, 3)


def i_strike(cv):
    bomb(cv, 4, 1, 1.0)


def i_aim(cv):
    for k in range(40):
        a = k / 40 * math.pi * 2
        cv.set(round(7.5 + math.cos(a) * 6), round(7.5 + math.sin(a) * 6), RED)
    cv.line(8, 1, 8, 5, WHITE)
    cv.line(8, 10, 8, 14, WHITE)
    cv.line(1, 8, 5, 8, WHITE)
    cv.line(10, 8, 14, 8, WHITE)
    cv.set(8, 8, RED)


# ---------------- Модули ----------------

def m_incendiary(cv):
    poly(cv, [(8, 1), (13, 8), (12, 13), (8, 15), (4, 13), (3, 8), (6, 6)], ORANGE)
    poly(cv, [(8, 6), (11, 10), (10, 13), (8, 14), (6, 13), (5, 10)], YEL)
    cv.rect(7, 11, 2, 3, WHITE)


def m_ap(cv):
    shell(cv, 6, 1, 13, tip=(60, 60, 70))
    cv.line(1, 14, 4, 11, WHITE)
    cv.line(11, 11, 14, 14, WHITE)


def m_explosive(cv):
    pts = []
    for k in range(16):
        a = k / 16 * math.pi * 2
        r = 7 if k % 2 == 0 else 3.5
        pts.append((8 + math.cos(a) * r, 8 + math.sin(a) * r))
    poly(cv, pts, ORANGE)
    cv.disc(8, 8, 2.4, YEL, shading=False)
    cv.set(8, 8, WHITE)


def m_tailgun(cv):
    plane(cv, 1, 1)
    cv.line(8, 13, 8, 15, YEL)
    cv.set(5, 15, YEL)
    cv.set(11, 15, YEL)


def m_rockets(cv):
    rocket(cv, 1, 2)
    rocket(cv, 6, 0)
    rocket(cv, 11, 2)


def m_wingman(cv):
    plane(cv, 0, 4, (150, 160, 140))
    cv.rect(11, 1, 4, 1, YEL)
    cv.rect(12, 0, 2, 3, YEL)


def m_ace(cv):
    for k in range(40):
        a = k / 40 * math.pi * 2
        cv.set(round(7.5 + math.cos(a) * 6.5), round(7.5 + math.sin(a) * 6.5), RED)
    pts = []
    for k in range(10):
        a = k / 10 * math.pi * 2 - math.pi / 2
        r = 5 if k % 2 == 0 else 2.2
        pts.append((8 + math.cos(a) * r, 8.3 + math.sin(a) * r))
    poly(cv, pts, YEL)


def m_glass(cv):
    poly(cv, [(2, 3), (14, 3), (14, 13), (2, 13)], (90, 150, 200))
    cv.rect(2, 8, 12, 1, DSTEEL)
    cv.rect(8, 3, 1, 10, DSTEEL)
    cv.line(4, 6, 6, 4, WHITE)
    cv.line(10, 11, 12, 9, WHITE)


def m_repair(cv):
    thick(cv, 3, 12, 11, 4, STEEL, 2)
    cv.disc(12, 3.5, 2.6, STEEL)
    cv.set(13, 2, (0, 0, 0, 0))
    cv.set(12, 3, (0, 0, 0, 0))
    cv.disc(3.5, 12.5, 2.2, STEEL)
    cv.disc(12, 12, 3, GREEN)
    cv.rect(11, 10, 2, 5, WHITE)
    cv.rect(10, 11, 5, 2, WHITE)


def m_extinguisher(cv):
    cv.rect(5, 4, 6, 11, RED)
    for y in range(4, 15):
        cv.set(5, y, shade(RED, 1.3))
        cv.set(10, y, shade(RED, 0.7))
    cv.rect(6, 2, 4, 2, DARK)
    cv.line(10, 2, 13, 4, DARK)
    cv.rect(6, 8, 4, 3, WHITE)


def m_parachute(cv):
    for y in range(2, 8):
        for x in range(1, 16):
            d = ((x - 8) / 7) ** 2 + ((y - 7) / 5) ** 2
            if d <= 1:
                cv.set(x, y, WHITE if (x // 3) % 2 == 0 else RED)
    for x0 in (2, 8, 14):
        cv.line(x0, 7, 8, 12, DSTEEL)
    cv.rect(7, 12, 3, 3, (90, 110, 70))


def m_medkit(cv):
    cv.box(2, 4, 12, 10, WHITE)
    cv.rect(6, 2, 4, 2, DSTEEL)
    cv.rect(7, 5, 2, 8, RED)
    cv.rect(4, 8, 8, 2, RED)


def m_flaps(cv):
    plane(cv, 1, 2)
    cv.line(0, 14, 3, 11, YEL)
    cv.line(15, 14, 12, 11, YEL)


def m_radar(cv):
    for k in range(3):
        for a in range(-40, 41, 8):
            r = 3 + k * 3
            aa = math.radians(a - 90)
            cv.set(round(8 + math.cos(aa) * r), round(12 + math.sin(aa) * r), GREEN)
    cv.disc(8, 12, 2, (40, 160, 70))
    cv.rect(7, 13, 2, 3, DSTEEL)


def m_wep(cv):
    poly(cv, [(10, 1), (3, 9), (7, 9), (5, 15), (13, 6), (9, 6), (11, 1)], YEL)


def m_bombbay(cv):
    bomb(cv, 0, 1, 0.9)
    bomb(cv, 8, 2, 0.9)


def m_magnet(cv):
    for y in range(2, 14):
        for x in range(2, 14):
            d = math.hypot(x + 0.5 - 8, y + 0.5 - 8)
            if 3.2 <= d <= 6.2 and y < 9:
                cv.set(x, y, RED)
    cv.rect(2, 8, 3, 5, RED)
    cv.rect(11, 8, 3, 5, RED)
    cv.rect(2, 12, 3, 2, STEEL)
    cv.rect(11, 12, 3, 2, STEEL)


def m_sync(cv):
    for k in range(8):
        a = k / 8 * math.pi * 2
        cv.disc(8 + math.cos(a) * 6, 8 + math.sin(a) * 6, 1.3, DSTEEL)
    cv.disc(8, 8, 5.5, STEEL)
    cv.disc(8, 8, 3.2, RED)
    cv.rect(7, 6, 1, 5, WHITE)
    cv.rect(7, 6, 3, 1, WHITE)
    cv.rect(9, 6, 1, 3, WHITE)
    cv.rect(7, 8, 3, 1, WHITE)


def m_trophy(cv):
    cv.disc(8, 10, 5, BROWN)
    cv.rect(6, 3, 4, 3, BROWN)
    cv.rect(5, 5, 6, 1, YEL)
    cv.disc(8, 10, 2.5, YEL)
    cv.set(8, 10, BROWN)


def m_press(cv):
    cv.box(2, 2, 12, 12, WHITE)
    cv.rect(3, 3, 10, 2, DARK)
    for y in (7, 9, 11):
        cv.rect(3, y, 5, 1, DSTEEL)
    cv.rect(9, 7, 4, 5, (130, 140, 150))


def m_lucky(cv):
    for (x, y) in ((5, 5), (11, 5), (5, 10), (11, 10)):
        cv.disc(x, y, 3.2, GREEN)
    cv.disc(8, 7.5, 2, shade(GREEN, 0.8))
    cv.line(8, 9, 10, 15, (40, 110, 40))


def m_supply(cv):
    cv.box(2, 6, 12, 9, BROWN)
    cv.rect(2, 9, 12, 1, shade(BROWN, 0.7))
    cv.disc(8, 3.5, 3, WHITE)
    cv.line(4, 4, 6, 7, DSTEEL)
    cv.line(12, 4, 10, 7, DSTEEL)


# ---------------- Интерфейс ----------------

def ui_coin(cv):
    cv.disc(8, 8, 6, YEL)
    cv.disc(8, 8, 4, shade(YEL, 0.85), shading=False)
    cv.rect(7, 5, 2, 6, shade(YEL, 1.25))


def ui_star(cv):
    pts = []
    for k in range(10):
        a = k / 10 * math.pi * 2 - math.pi / 2
        r = 7 if k % 2 == 0 else 3
        pts.append((8 + math.cos(a) * r, 8.5 + math.sin(a) * r))
    poly(cv, pts, YEL)


def ui_star_off(cv):
    pts = []
    for k in range(10):
        a = k / 10 * math.pi * 2 - math.pi / 2
        r = 7 if k % 2 == 0 else 3
        pts.append((8 + math.cos(a) * r, 8.5 + math.sin(a) * r))
    poly(cv, pts, (70, 72, 78))


def ui_lock(cv):
    for k in range(30):
        a = k / 30 * math.pi
        cv.set(round(8 + math.cos(a + math.pi) * 3.5), round(6 + math.sin(a + math.pi) * 4), STEEL)
    cv.rect(4, 6, 1, 2, STEEL)
    cv.rect(11, 6, 1, 2, STEEL)
    cv.box(3, 8, 10, 7, BRASS)
    cv.rect(7, 10, 2, 3, DARK)


def ui_medal(cv):
    cv.rect(5, 1, 3, 6, RED)
    cv.rect(8, 1, 3, 6, BLUE)
    cv.disc(8, 10.5, 4.5, YEL)
    cv.disc(8, 10.5, 2, shade(YEL, 0.75), shading=False)


ICONS = {
    "dmg": i_dmg, "rof": i_rof, "pattern": i_pattern, "armor": i_armor, "engine": i_engine,
    "special": i_special, "strike": i_strike, "aim": i_aim,
    "incendiary": m_incendiary, "ap": m_ap, "explosive": m_explosive, "tailgun": m_tailgun,
    "rockets": m_rockets, "wingman": m_wingman, "ace": m_ace, "glass": m_glass, "repair": m_repair,
    "extinguisher": m_extinguisher, "parachute": m_parachute, "medkit": m_medkit, "flaps": m_flaps,
    "radar": m_radar, "wep": m_wep, "bombbay": m_bombbay, "magnet": m_magnet, "sync": m_sync,
    "trophy": m_trophy, "press": m_press, "lucky": m_lucky, "supply": m_supply,
    "coin": ui_coin, "star": ui_star, "star_off": ui_star_off, "lock": ui_lock, "medal": ui_medal,
}

_cache = {}


def get(name, scale=1):
    key = (name, scale)
    s = _cache.get(key)
    if s is None:
        base = _cache.get((name, 1))
        if base is None:
            base = _icon(ICONS[name])
            _cache[(name, 1)] = base
        s = base if scale == 1 else pygame.transform.scale(base, (16 * scale, 16 * scale))
        _cache[key] = s
    return s
