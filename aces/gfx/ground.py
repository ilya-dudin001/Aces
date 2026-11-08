"""Пиксельные спрайты наземной и морской техники, построек и турелей."""
import math
import pygame

from ..util import shade, mix, hash2, vnoise

OUT = (18, 20, 22)

THEATER_ARMOR = {
    "grey": ((84, 88, 92), (64, 68, 72)),
    "green": ((164, 146, 92), (82, 96, 60)),
    "desert": ((188, 160, 104), (150, 124, 80)),
    "winter": ((208, 208, 202), (110, 112, 104)),
}


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[None] * w for _ in range(h)]

    def set(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[y][x]
        return None

    def rect(self, x, y, w, h, c):
        for yy in range(int(y), int(y + h)):
            for xx in range(int(x), int(x + w)):
                self.set(xx, yy, c)

    def box(self, x, y, w, h, c, bevel=True):
        """Объёмный прямоугольник: светлый верх/лево, тёмный низ/право."""
        self.rect(x, y, w, h, c)
        if bevel:
            for xx in range(x, x + w):
                self.set(xx, y, shade(c, 1.25))
                self.set(xx, y + h - 1, shade(c, 0.7))
            for yy in range(y, y + h):
                self.set(x, yy, shade(c, 1.15))
                self.set(x + w - 1, yy, shade(c, 0.75))

    def disc(self, cx, cy, r, c, shading=True):
        for yy in range(int(cy - r - 1), int(cy + r + 2)):
            for xx in range(int(cx - r - 1), int(cx + r + 2)):
                dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
                d = math.hypot(dx, dy)
                if d <= r:
                    f = 1.0
                    if shading:
                        f = 1.0 - (dx + dy) / (r * 2.2 + 0.01) * 0.35
                    self.set(xx, yy, shade(c, f))

    def line(self, x0, y0, x1, y1, c):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            t = i / max(1, n)
            self.set(round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t), c)

    def outline(self):
        add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x] is None:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        c = self.get(x + dx, y + dy)
                        if c is not None and c != OUT:
                            add.append((x, y))
                            break
        for x, y in add:
            self.px[y][x] = OUT
        return self

    def surface(self):
        surf = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        for y in range(self.h):
            row = self.px[y]
            for x in range(self.w):
                c = row[x]
                if c is not None:
                    if len(c) == 4:
                        surf.set_at((x, y), c)
                    else:
                        surf.set_at((x, y), (*c, 255))
        return surf


def wrecked(surf, seed=1):
    """Сгоревшая версия спрайта: потемнение, копоть, пятна."""
    s = surf.copy()
    w, h = s.get_size()
    for y in range(h):
        for x in range(w):
            c = s.get_at((x, y))
            if c.a == 0:
                continue
            n = vnoise(x * 0.4, y * 0.4, seed)
            f = 0.32 + 0.25 * n
            r, g, b = shade((c.r, c.g, c.b), f)
            g2 = int(r * 0.3 + g * 0.6 + b * 0.1)
            col = (int((r + g2) / 2 + 6), int((g + g2) / 2 + 2), int((b + g2) / 2))
            if hash2(x, y, seed) > 0.93:
                col = (210, 110, 40)
            s.set_at((x, y), (*col, c.a))
    return s


def flash(surf):
    s = surf.copy()
    s.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return s


def shadow_of(surf, alpha=80):
    s = surf.copy()
    s.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
    s.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return s


# ---------------- Танки и машины (нос вверх) ----------------

def _treads(cv, x, y0, y1, w, frame):
    for yy in range(y0, y1):
        for xx in range(x, x + w):
            c = (46, 44, 40)
            if (yy + frame) % 3 == 0:
                c = (78, 74, 66)
            if xx == x:
                c = shade(c, 0.85)
            cv.set(xx, yy, c)


def tank_hull(theater="grey", heavy=False, frame=0):
    base, camo = THEATER_ARMOR[theater]
    if heavy:
        w, h, tw = 18, 24, 4
    else:
        w, h, tw = 14, 20, 3
    cv = Canvas(w + 2, h + 2)
    _treads(cv, 1, 1, h + 1, tw, frame)
    _treads(cv, w + 1 - tw, 1, h + 1, tw, frame)
    hx0, hx1 = 1 + tw - 1, w + 1 - tw + 1
    for yy in range(2, h):
        for xx in range(hx0, hx1):
            c = base
            if vnoise(xx * 0.35, yy * 0.35, 7) > 0.62 and theater in ("green", "winter"):
                c = camo
            f = 1.0
            if yy == 2:
                f = 1.3
            if xx == hx0:
                f = 1.15
            if xx == hx1 - 1:
                f = 0.75
            if yy == h - 1:
                f = 0.7
            cv.set(xx, yy, shade(c, f))
    # Решётки моторного отсека
    for yy in range(h - 6, h - 2):
        if yy % 2 == 0:
            for xx in range(hx0 + 2, hx1 - 2):
                cv.set(xx, yy, shade(base, 0.62))
    # Лобовой лист, фары, инструмент
    cv.set(hx0 + 1, 3, (230, 220, 160))
    cv.set(hx1 - 2, 3, (230, 220, 160))
    cv.line(hx0 + 1, h - 8, hx0 + 1, h - 12, (110, 80, 50))
    return cv.outline().surface()


def tank_turret(theater="grey", heavy=False):
    base, camo = THEATER_ARMOR[theater]
    S = 31 if heavy else 25
    c0 = S // 2
    cv = Canvas(S, S)
    blen = 13 if heavy else 10
    # Ствол (вверх)
    for yy in range(c0 - blen - 1, c0 - 3):
        cv.set(c0, yy, (56, 58, 58))
        cv.set(c0 + 1, yy, (36, 38, 38))
    if heavy:
        cv.rect(c0 - 1, c0 - blen - 2, 4, 2, (60, 62, 62))
    tw, th = (11, 11) if heavy else (8, 9)
    x0, y0 = c0 - tw // 2 + 1, c0 - th // 2 + 1
    for yy in range(y0, y0 + th):
        for xx in range(x0, x0 + tw):
            r = 1 if (yy in (y0, y0 + th - 1) and xx in (x0, x0 + tw - 1)) else 0
            if r:
                continue
            c = base
            if vnoise(xx * 0.4, yy * 0.4, 9) > 0.6 and theater in ("green", "winter"):
                c = camo
            f = 1.12 - (xx - x0) / tw * 0.35 - (yy - y0) / th * 0.12
            cv.set(xx, yy, shade(c, f))
    # Командирская башенка
    cv.disc(x0 + tw - 3, y0 + th - 3, 1.6, shade(base, 0.85))
    cv.set(x0 + tw - 3, y0 + th - 3, (30, 30, 30))
    return cv.outline().surface()


def truck(theater="grey", kind="truck"):
    base, camo = THEATER_ARMOR[theater]
    if kind == "truck":
        cv = Canvas(11, 20)
        for wy in (3, 4, 13, 14, 16, 17):
            cv.set(0, wy, (30, 30, 30))
            cv.set(10, wy, (30, 30, 30))
        cv.box(1, 1, 9, 6, base)
        cv.rect(2, 2, 7, 2, (60, 80, 100))
        cv.set(2, 2, (150, 180, 200))
        canvas = (150, 136, 100) if theater != "winter" else (200, 200, 194)
        cv.box(1, 7, 9, 12, canvas)
        for yy in range(8, 18, 3):
            for xx in range(2, 9):
                cv.set(xx, yy, shade(canvas, 0.82))
    else:  # halftrack
        cv = Canvas(12, 22)
        _treads(cv, 0, 9, 21, 2, 0)
        _treads(cv, 10, 9, 21, 2, 0)
        cv.set(1, 3, (30, 30, 30))
        cv.set(10, 3, (30, 30, 30))
        cv.box(2, 1, 8, 7, base)
        cv.rect(3, 7, 6, 1, (60, 80, 100))
        cv.box(2, 8, 8, 13, base)
        cv.rect(3, 10, 6, 9, shade(base, 0.55))
        for yy in (11, 13, 15, 17):
            cv.set(4, yy, (120, 100, 70))
            cv.set(7, yy, (120, 100, 70))
    return cv.outline().surface()


def flak_base(theater="grey"):
    cv = Canvas(24, 24)
    sand = (176, 160, 116) if theater != "winter" else (220, 220, 214)
    for yy in range(24):
        for xx in range(24):
            d = math.hypot(xx + 0.5 - 12, yy + 0.5 - 12)
            if 7.5 <= d <= 11:
                ang = math.atan2(yy - 12, xx - 12)
                seg = int((ang + math.pi) / (math.pi * 2) * 14)
                f = 1.1 - (d - 7.5) / 3.5 * 0.3
                if abs((ang + math.pi) / (math.pi * 2) * 14 - seg - 0.5) > 0.42:
                    f *= 0.7
                f -= (xx + yy - 24) / 48 * 0.3
                cv.set(xx, yy, shade(sand, f))
            elif d < 7.5:
                cv.set(xx, yy, shade((96, 84, 62), 0.9 + hash2(xx, yy, 3) * 0.15))
    return cv.outline().surface()


def flak_gun(theater="grey"):
    base, _ = THEATER_ARMOR[theater]
    S = 21
    c = S // 2
    cv = Canvas(S, S)
    for bx in (c - 2, c + 2):
        for yy in range(1, c - 1):
            cv.set(bx, yy, (50, 52, 52))
    for bx in (c - 1, c + 1):
        for yy in range(3, c - 1):
            cv.set(bx, yy, (40, 42, 42))
    cv.box(c - 4, c - 3, 9, 7, base)
    cv.rect(c - 2, c - 1, 5, 3, shade(base, 0.7))
    cv.set(c, c, (200, 200, 190))
    return cv.outline().surface()


def bunker(theater="grey"):
    cv = Canvas(26, 22)
    conc = (150, 150, 144) if theater != "desert" else (190, 172, 130)
    for yy in range(1, 21):
        for xx in range(1, 25):
            if (xx < 4 and yy < 4 - xx + 1) or (xx > 21 and yy < xx - 21 + 1):
                continue
            f = 1.08 - (yy / 22) * 0.3 + (hash2(xx, yy, 5) - 0.5) * 0.1
            if xx in (1, 2):
                f += 0.1
            if xx in (23, 24):
                f -= 0.15
            c = conc
            if vnoise(xx * 0.3, yy * 0.3, 12) > 0.66:
                c = (92, 104, 70)
            cv.set(xx, yy, shade(c, f))
    cv.rect(6, 17, 14, 2, (20, 20, 20))
    cv.rect(7, 16, 12, 1, shade(conc, 0.6))
    return cv.outline().surface()


def bunker_gun():
    S = 19
    c = S // 2
    cv = Canvas(S, S)
    for yy in range(1, c):
        cv.set(c, yy, (44, 46, 46))
        cv.set(c + 1, yy, (30, 32, 32))
    cv.disc(c + 0.5, c + 0.5, 4.2, (120, 120, 114))
    cv.set(c, c, (40, 40, 40))
    return cv.outline().surface()


# ---------------- Корабли ----------------

def ship(kind="destroyer"):
    if kind == "destroyer":
        w, h = 18, 86
        deck, hull = (118, 124, 132), (82, 88, 96)
    elif kind == "cargo":
        w, h = 22, 72
        deck, hull = (120, 92, 62), (70, 62, 60)
    elif kind == "sboat":
        w, h = 10, 32
        deck, hull = (128, 134, 138), (90, 96, 100)
    else:  # battleship
        w, h = 44, 196
        deck, hull = (136, 116, 86), (88, 94, 102)
    cv = Canvas(w + 2, h + 2)
    cx = (w + 2) / 2
    for yy in range(1, h + 1):
        t = (yy - 1) / h
        if t < 0.22:
            hw = (w / 2) * math.sqrt(t / 0.22) * 0.98
        elif t > 0.9:
            hw = (w / 2) * (1 - (t - 0.9) / 0.1 * 0.35)
        else:
            hw = w / 2
        for xx in range(w + 2):
            dx = xx + 0.5 - cx
            if abs(dx) <= hw:
                edge = abs(dx) > hw - 1.5
                c = hull if edge else deck
                f = 1.0 - dx / (w) * 0.4
                if not edge and kind in ("battleship", "cargo") and int(yy) % 3 == 0:
                    f *= 0.92
                cv.set(xx, yy, shade(c, f))
    cxi = int(cx)
    if kind == "destroyer":
        cv.box(cxi - 4, 28, 8, 12, (150, 154, 160))
        cv.rect(cxi - 3, 29, 6, 2, (60, 80, 100))
        cv.box(cxi - 3, 42, 6, 8, (60, 60, 62))
        cv.rect(cxi - 2, 43, 4, 2, (24, 24, 24))
        cv.box(cxi - 3, 52, 6, 7, (60, 60, 62))
        cv.rect(cxi - 2, 53, 4, 2, (24, 24, 24))
        cv.box(cxi - 3, 62, 6, 6, (140, 144, 150))
        for yy in range(70, 74):
            cv.rect(cxi - 2, yy, 4, 1, (70, 74, 80))
    elif kind == "cargo":
        for hy in (14, 26, 38):
            cv.box(cxi - 6, hy, 12, 9, (96, 72, 50))
            for xx in range(cxi - 5, cxi + 5, 2):
                cv.rect(xx, hy + 1, 1, 7, (76, 56, 40))
        cv.box(cxi - 7, 50, 14, 12, (200, 196, 186))
        cv.rect(cxi - 5, 51, 10, 2, (60, 80, 100))
        cv.box(cxi - 2, 56, 4, 5, (40, 40, 40))
        cv.line(cxi - 8, 22, cxi + 8, 20, (40, 40, 40))
        cv.line(cxi - 8, 34, cxi + 8, 32, (40, 40, 40))
    elif kind == "sboat":
        cv.box(cxi - 2, 12, 4, 6, (150, 154, 160))
        cv.rect(cxi - 1, 12, 2, 1, (60, 80, 100))
        cv.rect(cxi - 4, 20, 1, 8, (60, 60, 60))
        cv.rect(cxi + 3, 20, 1, 8, (60, 60, 60))
    else:
        cv.box(cxi - 9, 70, 18, 30, (150, 152, 156))
        cv.rect(cxi - 7, 72, 14, 3, (60, 80, 100))
        cv.box(cxi - 6, 88, 12, 9, (170, 172, 176))
        cv.box(cxi - 5, 104, 10, 16, (70, 70, 72))
        cv.rect(cxi - 4, 106, 8, 4, (26, 26, 26))
        cv.box(cxi - 8, 122, 16, 18, (150, 152, 156))
        for yy in range(144, 150):
            cv.rect(cxi - 4, yy, 8, 1, (90, 92, 98))
        cv.line(cxi - 18, 108, cxi + 18, 108, (60, 62, 64))
    return cv.outline().surface()


def ship_turret(size=1):
    S = 25 if size == 1 else 41
    c = S // 2
    cv = Canvas(S, S)
    r = 4.5 if size == 1 else 8.5
    blen = 9 if size == 1 else 16
    barrels = (0,) if size == 1 else (-3, 0, 3)
    for bx in barrels:
        for yy in range(c - blen, c - 1):
            cv.set(c + bx, yy, (60, 62, 64))
            if size > 1:
                cv.set(c + bx + 1, yy, (40, 42, 44))
    for yy in range(S):
        for xx in range(S):
            dx, dy = xx + 0.5 - c - 0.5, yy + 0.5 - c - 0.5
            if dy < -r * 0.2:
                d = math.hypot(dx * 1.0, dy * 1.4)
            else:
                d = max(abs(dx), abs(dy) * 1.2)
            if d <= r:
                f = 1.12 - (dx + dy) / (r * 4) - (d / r) * 0.15
                cv.set(xx, yy, shade((128, 132, 138), f))
    return cv.outline().surface()


# ---------------- Поезд ----------------

def train_car(kind="loco"):
    if kind == "loco":
        cv = Canvas(14, 32)
        cv.box(2, 1, 10, 22, (40, 40, 42))
        for yy in range(2, 22):
            for xx in range(3, 11):
                f = 1.3 - abs(xx - 6.5) / 4 * 0.6
                cv.set(xx, yy, shade((52, 52, 56), f))
        for yy in (6, 12, 18):
            cv.rect(3, yy, 8, 1, (90, 70, 40))
        cv.disc(7, 4, 1.8, (30, 30, 30))
        cv.box(1, 23, 12, 8, (70, 30, 28))
        cv.rect(3, 24, 8, 2, (20, 20, 20))
        cv.set(4, 0, (220, 200, 120))
        cv.set(9, 0, (220, 200, 120))
    elif kind == "flak":
        cv = Canvas(14, 30)
        cv.box(1, 1, 12, 28, (90, 84, 70))
        for yy in range(3, 28, 4):
            cv.rect(2, yy, 10, 1, (66, 60, 50))
        cv.box(3, 9, 8, 12, (150, 140, 110))
    else:
        cv = Canvas(14, 30)
        col = (110, 64, 44) if kind == "box" else (72, 78, 64)
        cv.box(1, 1, 12, 28, col)
        for yy in range(3, 28, 3):
            cv.rect(2, yy, 10, 1, shade(col, 0.8))
        cv.rect(6, 2, 2, 26, shade(col, 1.15))
    return cv.outline().surface()


# ---------------- Постройки ----------------

def house(seed=0, theater="green"):
    rnd = hash2(seed, 1, 77)
    w = 14 + int(rnd * 6)
    h = 12 + int(hash2(seed, 2, 77) * 6)
    cv = Canvas(w + 2, h + 2)
    if theater == "desert":
        roof = (206, 190, 150)
        wall = (220, 206, 168)
        cv.box(1, 1, w, h, wall)
        cv.rect(3, 3, w - 4, h - 4, shade(roof, 0.95))
        cv.set(w - 3, 3, (60, 50, 40))
    else:
        roof = [(158, 66, 48), (120, 84, 60), (96, 96, 104), (170, 80, 56)][int(rnd * 4) % 4]
        if theater == "winter":
            roof = (226, 228, 232)
        for yy in range(1, h + 1):
            for xx in range(1, w + 1):
                f = 1.15 if yy - 1 < h / 2 else 0.78
                if (yy % 2 == 0) and theater != "winter":
                    f *= 0.92
                cv.set(xx, yy, shade(roof, f))
        cv.rect(1, h // 2 + 1, w, 1, shade(roof, 1.35))
        cv.box(w - 4, 2, 2, 3, (110, 90, 80))
    return cv.outline().surface()


def hangar():
    cv = Canvas(38, 30)
    for yy in range(1, 29):
        for xx in range(1, 37):
            t = (xx - 1) / 35
            f = 0.7 + math.sin(t * math.pi) * 0.5 - t * 0.15
            c = (112, 116, 104)
            if yy % 4 == 0:
                f *= 0.85
            cv.set(xx, yy, shade(c, f))
    cv.rect(8, 27, 22, 2, (30, 30, 30))
    return cv.outline().surface()


def factory():
    cv = Canvas(46, 36)
    for yy in range(1, 35):
        for xx in range(1, 45):
            saw = (xx - 1) % 8
            f = 0.75 + saw / 8 * 0.5
            cv.set(xx, yy, shade((122, 104, 92), f))
    for yy in range(1, 35):
        for xx in range(1, 45):
            if (xx - 1) % 8 == 7:
                cv.set(xx, yy, (150, 180, 200) if yy % 3 else (90, 100, 110))
    cv.disc(38, 28, 3.6, (120, 72, 56))
    cv.disc(38, 28, 1.8, (26, 22, 20), shading=False)
    return cv.outline().surface()


def fuel_tanks():
    cv = Canvas(30, 26)
    for (x, y, r) in ((8, 8, 6), (21, 8, 6), (8, 19, 5.5), (21, 19, 5.5)):
        cv.disc(x, y, r, (178, 176, 160))
        cv.disc(x - 1, y - 1, r * 0.3, (210, 208, 196), shading=False)
    return cv.outline().surface()


def radar():
    cv = Canvas(24, 24)
    cv.box(6, 12, 12, 10, (110, 112, 100))
    for yy in range(2, 14):
        for xx in range(3, 21):
            if abs(xx - 11.5) < 8.5 and (yy - 2) < 9:
                f = 1.2 if (xx + yy) % 2 else 0.8
                cv.set(xx, yy, shade((150, 150, 150), f))
    return cv.outline().surface()


def crater(r=6, seed=0):
    S = int(r * 2 + 3)
    surf = pygame.Surface((S, S), pygame.SRCALPHA)
    c = S / 2
    for y in range(S):
        for x in range(S):
            d = math.hypot(x + 0.5 - c, y + 0.5 - c) / r
            d += (hash2(x, y, seed) - 0.5) * 0.25
            if d < 0.55:
                surf.set_at((x, y), (40, 34, 28, 210))
            elif d < 0.85:
                surf.set_at((x, y), (70, 60, 48, 170))
            elif d < 1.05:
                surf.set_at((x, y), (120, 106, 86, 110))
    return surf
