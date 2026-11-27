"""Пиксельные спрайты наземной и морской техники, построек и турелей."""
import math
import numpy as np
import pygame

from ..util import shade, mix, hash2, vnoise

OUT = (18, 20, 22)

THEATER_ARMOR = {
    "grey": ((84, 88, 92), (64, 68, 72)),
    "green": ((164, 146, 92), (82, 96, 60)),
    "desert": ((188, 160, 104), (150, 124, 80)),
    "winter": ((208, 208, 202), (110, 112, 104)),
}


_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0


def polish(surf, strength=1.0, seed=0, depth=3):
    """Единый проход объёма для наземных спрайтов (numpy).

    Карта высот = расстояние до края силуэта (в пикселях, до depth); её
    градиент освещается сверху-слева — получается скругление/фаска любой формы.
    Плюс лёгкий износ, осветление к верху и тонированный контур (как у самолётов).
    """
    w, h = surf.get_size()
    rgb = pygame.surfarray.array3d(surf).astype(np.float32).transpose(1, 0, 2)
    a = pygame.surfarray.array_alpha(surf).T
    outl = (a > 0) & (np.abs(rgb - np.array(OUT, np.float32)).sum(axis=2) < 4)
    body = (a > 0) & ~outl
    hgt = body.astype(np.float32)
    cur = body.copy()
    for _ in range(depth - 1):
        er = cur.copy()
        er[1:, :] &= cur[:-1, :]
        er[:-1, :] &= cur[1:, :]
        er[:, 1:] &= cur[:, :-1]
        er[:, :-1] &= cur[:, 1:]
        hgt += er
        cur = er
    hgt /= depth
    gx = np.zeros_like(hgt)
    gy = np.zeros_like(hgt)
    gx[:, 1:-1] = hgt[:, 2:] - hgt[:, :-2]
    gy[1:-1, :] = hgt[2:, :] - hgt[:-2, :]
    light = -(gx + gy)  # сверху-слева
    Y, X = np.mgrid[0:h, 0:w]
    th = _BAYER[Y % 4, X % 4]
    rnd = (np.sin(X * 12.9898 + Y * 78.233 + seed * 3.1) * 43758.5453) % 1.0
    f = 1 + light * 0.32 * strength + (0.5 - Y / max(1, h)) * 0.06
    f += np.where(rnd > 0.93, 0.08, 0) - np.where(rnd < 0.05, 0.07, 0)
    f = np.round((f + (th - 0.5) * 0.04) / 0.05) * 0.05
    out = np.where(f[..., None] >= 1, rgb + (255 - rgb) * (f[..., None] - 1), rgb * f[..., None])
    rgb = np.where(body[..., None], np.clip(out, 0, 255), rgb)
    # тонированный контур: тёмный оттенок соседнего цвета
    if outl.any():
        nb = np.zeros_like(rgb)
        cnt = np.zeros((h, w), np.float32)
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            sh = np.roll(np.roll(rgb, dy, 0), dx, 1)
            m = np.roll(np.roll(body, dy, 0), dx, 1)
            nb += sh * m[..., None]
            cnt += m
        nb /= np.maximum(cnt, 1)[..., None]
        tinted = np.array(OUT, np.float32) * 0.72 + nb * 0.42 * 0.28
        rgb = np.where((outl & (cnt > 0))[..., None], tinted, rgb)
    arr = np.dstack([rgb.astype(np.uint8), a.astype(np.uint8)])
    res = pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (w, h), "RGBA")
    try:
        return res.convert_alpha()
    except pygame.error:
        return res.copy()


class Canvas:
    def __init__(self, w, h, polish=True, depth=3):
        self.w, self.h = w, h
        self.px = [[None] * w for _ in range(h)]
        self.polish = polish
        self.depth = depth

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
        if self.polish:
            return polish(surf, depth=self.depth)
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
        w, h, tw = 18, 25, 4
    else:
        w, h, tw = 14, 20, 3
    cv = Canvas(w + 2, h + 2)
    _treads(cv, 1, 1, h + 1, tw, frame)
    _treads(cv, w + 1 - tw, 1, h + 1, tw, frame)
    # опорные катки видны под крыльями — светлые точки по гусенице
    for yy in range(3 + frame % 2, h, 4 if heavy else 3):
        cv.set(1 + tw // 2, yy, (96, 92, 84))
        cv.set(w + 1 - tw + tw // 2, yy, (96, 92, 84))
    hx0, hx1 = 1 + tw - 1, w + 1 - tw + 1
    for yy in range(2, h):
        for xx in range(hx0, hx1):
            c = base
            if vnoise(xx * 0.35, yy * 0.35, 7) > 0.62 and theater in ("green", "winter", "desert"):
                c = camo
            cv.set(xx, yy, c)
    # надгусеничные полки (крылья) — тонкая светлая кромка
    for yy in range(2, h):
        cv.set(hx0, yy, shade(base, 1.18))
        cv.set(hx1 - 1, yy, shade(base, 0.72))
    # лобовой лист: наклонная плита + стык
    for xx in range(hx0 + 1, hx1 - 1):
        cv.set(xx, 2, shade(base, 1.3))
        cv.set(xx, 5, shade(base, 0.78))
    # люки мехвода и стрелка
    cv.rect(hx0 + 2, 3, 2, 2, shade(base, 0.7))
    cv.rect(hx1 - 4, 3, 2, 2, shade(base, 0.7))
    cv.set(hx0 + 2, 3, shade(base, 1.2))
    cv.set(hx1 - 4, 3, shade(base, 1.2))
    # фары
    cv.set(hx0 + 1, 2, (236, 226, 170))
    cv.set(hx1 - 2, 2, (236, 226, 170))
    # моторный отсек: жалюзи и выхлопы
    for yy in range(h - 7, h - 1):
        if yy % 2 == 0:
            for xx in range(hx0 + 2, hx1 - 2):
                cv.set(xx, yy, shade(base, 0.58))
    cv.set(hx0 + 2, h - 1, (40, 36, 34))
    cv.set(hx1 - 3, h - 1, (40, 36, 34))
    # ЗИП: лом/кувалда, запасные траки на лобовом листе
    cv.line(hx0 + 1, h - 9, hx0 + 1, h - 13, (122, 88, 54))
    cv.set(hx0 + 1, h - 13, (70, 70, 72))
    if heavy:
        for xx in range(hx0 + 3, hx1 - 3, 2):
            cv.set(xx, 6, (58, 56, 50))
    return cv.outline().surface()


def tank_turret(theater="grey", heavy=False):
    base, camo = THEATER_ARMOR[theater]
    S = 31 if heavy else 25
    c0 = S // 2
    cv = Canvas(S, S, depth=4)
    blen = 13 if heavy else 10
    # ствол: светлая грань + тень, дульный тормоз
    for yy in range(c0 - blen - 1, c0 - 3):
        cv.set(c0, yy, (78, 80, 80))
        cv.set(c0 + 1, yy, (40, 42, 42))
    if heavy:
        cv.rect(c0 - 1, c0 - blen - 2, 4, 2, (66, 68, 68))
        cv.set(c0 - 1, c0 - blen - 2, (100, 102, 100))
    else:
        cv.rect(c0, c0 - blen - 2, 2, 1, (56, 58, 58))
    tw, th = (12, 12) if heavy else (9, 10)
    x0, y0 = c0 - tw // 2 + 1, c0 - th // 2 + 1
    for yy in range(y0, y0 + th):
        for xx in range(x0, x0 + tw):
            corner = (yy in (y0, y0 + th - 1) and xx in (x0, x0 + tw - 1))
            if corner or (heavy and yy == y0 and xx in (x0 + 1, x0 + tw - 2)):
                continue
            c = base
            if vnoise(xx * 0.4, yy * 0.4, 9) > 0.6 and theater in ("green", "winter", "desert"):
                c = camo
            cv.set(xx, yy, c)
    # маска пушки
    cv.rect(c0 - 1, y0 - 1, 4, 2, shade(base, 0.85))
    cv.set(c0 - 1, y0 - 1, shade(base, 1.25))
    # командирская башенка с люком, люк заряжающего, перископ
    cv.disc(x0 + tw - 3, y0 + th - 4, 2.0 if heavy else 1.6, shade(base, 0.9))
    cv.set(x0 + tw - 3, y0 + th - 4, (30, 30, 30))
    cv.rect(x0 + 2, y0 + th - 4, 2, 2, shade(base, 0.72))
    cv.set(x0 + 2, y0 + th - 4, shade(base, 1.25))
    cv.set(x0 + 2, y0 + 2, (40, 60, 70))
    # ящик на корме башни
    cv.rect(x0 + 2, y0 + th, tw - 4, 2 if heavy else 1, shade(base, 0.74))
    return cv.outline().surface()

def truck(theater="grey", kind="truck"):
    base, camo = THEATER_ARMOR[theater]
    if kind == "truck":
        cv = Canvas(11, 20)
        for wy in (3, 4, 13, 14, 16, 17):
            cv.set(0, wy, (30, 30, 30))
            cv.set(10, wy, (30, 30, 30))
        cv.box(2, 0, 7, 3, shade(base, 0.92))  # капот
        cv.rect(3, 1, 5, 1, shade(base, 0.7))
        cv.box(1, 3, 9, 4, base)  # кабина
        cv.rect(2, 3, 7, 2, (58, 80, 102))
        cv.set(2, 3, (160, 196, 218))
        cv.set(3, 3, (120, 156, 180))
        canvas = (152, 138, 100) if theater != "winter" else (204, 204, 198)
        if theater == "grey":
            canvas = (96, 104, 84)
        cv.box(1, 7, 9, 12, canvas)
        for yy in range(8, 18, 3):
            for xx in range(2, 9):
                cv.set(xx, yy, shade(canvas, 0.78))
            cv.set(1, yy, shade(canvas, 1.2))
        cv.rect(5, 8, 1, 10, shade(canvas, 1.12))  # конёк тента
    else:  # halftrack
        cv = Canvas(12, 22)
        _treads(cv, 0, 9, 21, 2, 0)
        _treads(cv, 10, 9, 21, 2, 0)
        cv.set(1, 3, (30, 30, 30))
        cv.set(10, 3, (30, 30, 30))
        cv.box(2, 1, 8, 7, base)
        cv.rect(3, 2, 6, 1, shade(base, 0.7))
        cv.rect(3, 7, 6, 1, (58, 80, 102))
        cv.box(2, 8, 8, 13, base)
        cv.rect(3, 10, 6, 9, shade(base, 0.5))
        for yy in (11, 13, 15, 17):
            cv.set(4, yy, (126, 104, 72))
            cv.set(7, yy, (126, 104, 72))
        cv.rect(5, 9, 2, 3, (60, 62, 62))  # пулемёт со щитком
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
        deck, hull = (126, 132, 140), (78, 84, 94)
    elif kind == "cargo":
        w, h = 22, 72
        deck, hull = (128, 100, 68), (66, 58, 58)
    elif kind == "sboat":
        w, h = 10, 32
        deck, hull = (132, 138, 142), (86, 92, 98)
    else:  # battleship
        w, h = 44, 196
        deck, hull = (150, 128, 94), (84, 90, 100)
    cv = Canvas(w + 2, h + 2, depth=2)
    cx = (w + 2) / 2
    cxi = int(cx)
    rows = []
    for yy in range(1, h + 1):
        t = (yy - 1) / h
        if t < 0.22:
            hw = (w / 2) * math.sqrt(t / 0.22) * 0.98
        elif t > 0.9:
            hw = (w / 2) * (1 - (t - 0.9) / 0.1 * 0.35)
        else:
            hw = w / 2
        rows.append(hw)
        for xx in range(w + 2):
            dx = xx + 0.5 - cx
            if abs(dx) <= hw:
                edge = abs(dx) > hw - 1.5
                c = hull if edge else deck
                f = 1.0 - dx / w * 0.3
                if not edge:
                    # продольный настил палубы (доски / стальные листы)
                    if kind in ("battleship", "cargo") and xx % 2 == 0:
                        f *= 0.94
                    if kind in ("destroyer", "sboat") and yy % 7 == 0:
                        f *= 0.9
                    if abs(abs(dx) - (hw - 2)) < 0.5:
                        f *= 1.18  # леера вдоль борта
                else:
                    if dx < 0:
                        f *= 1.12
                    if (yy // 3) % 2 and abs(dx) > hw - 0.8:
                        f *= 0.9  # шпангоуты / ватерлиния
                cv.set(xx, yy, shade(c, f))
    # клюзы и якорная цепь на баке
    if kind != "sboat":
        cv.set(cxi - 3, 6, (30, 30, 32))
        cv.set(cxi + 2, 6, (30, 30, 32))
        cv.line(cxi - 2, 7, cxi - 1, 14, (70, 70, 74))
        cv.line(cxi + 1, 7, cxi, 14, (70, 70, 74))
    if kind == "destroyer":
        steel = (156, 160, 168)
        # мостик с окнами
        cv.box(cxi - 4, 26, 8, 12, steel)
        cv.rect(cxi - 3, 27, 6, 2, (54, 76, 98))
        cv.set(cxi - 3, 27, (150, 190, 214))
        cv.rect(cxi - 1, 31, 2, 4, (110, 114, 120))  # дальномер
        # две трубы с тёмным зевом и полосой
        for fy in (41, 51):
            cv.box(cxi - 3, fy, 6, 8, (98, 100, 104))
            cv.rect(cxi - 2, fy + 1, 4, 3, (22, 22, 22))
            cv.rect(cxi - 3, fy + 5, 6, 1, (180, 60, 50))
        # торпедные аппараты (поперёк корпуса)
        for ty in (61, 66):
            cv.rect(cxi - 6, ty, 12, 2, (70, 74, 80))
            cv.rect(cxi - 6, ty, 12, 1, (120, 124, 130))
        # шлюпки по бортам
        for sy in (34, 47):
            cv.box(1, sy, 2, 5, (220, 220, 214), bevel=False)
            cv.box(w - 1, sy, 2, 5, (220, 220, 214), bevel=False)
        # бомбосбрасыватели на юте
        for yy in range(78, 84, 2):
            cv.set(cxi - 3, yy, (40, 40, 42))
            cv.set(cxi + 2, yy, (40, 40, 42))
    elif kind == "cargo":
        for hy in (12, 25, 38):
            cv.box(cxi - 6, hy, 12, 10, (98, 108, 78))  # брезент трюма
            for xx in range(cxi - 5, cxi + 6, 3):
                cv.rect(xx, hy + 1, 1, 8, (78, 86, 62))
            cv.rect(cxi - 6, hy + 4, 12, 1, (64, 52, 40))  # стяжка
        # мачты и грузовые стрелы
        for my in (23, 36):
            cv.disc(cxi + 0.5, my + 0.5, 1.4, (70, 60, 50))
            cv.line(cxi - 7, my - 1, cxi + 7, my - 3, (44, 40, 38))
        cv.box(cxi - 7, 50, 14, 13, (214, 210, 200))
        cv.rect(cxi - 5, 51, 10, 2, (56, 78, 100))
        cv.set(cxi - 5, 51, (150, 190, 214))
        cv.box(cxi - 2, 56, 5, 6, (46, 46, 46))
        cv.rect(cxi - 2, 58, 5, 1, (190, 50, 40))
        cv.box(1, 52, 2, 6, (220, 120, 40), bevel=False)  # спасательные шлюпки
        cv.box(w - 1, 52, 2, 6, (220, 120, 40), bevel=False)
    elif kind == "sboat":
        cv.box(cxi - 2, 11, 5, 7, (152, 156, 162))
        cv.rect(cxi - 1, 11, 3, 1, (54, 76, 98))
        cv.set(cxi, 8, (60, 60, 60))  # носовая пушка
        cv.set(cxi, 7, (40, 40, 40))
        for tx in (cxi - 4, cxi + 3):  # торпедные трубы
            cv.rect(tx, 18, 1, 9, (64, 66, 70))
            cv.set(tx, 18, (110, 112, 118))
        cv.rect(cxi - 1, 26, 2, 2, (70, 72, 76))
    else:
        cv.box(cxi - 9, 70, 18, 30, (154, 156, 160))
        cv.rect(cxi - 7, 72, 14, 3, (54, 76, 98))
        cv.box(cxi - 6, 88, 12, 9, (174, 176, 180))
        cv.box(cxi - 5, 104, 10, 16, (72, 72, 74))
        cv.rect(cxi - 4, 106, 8, 4, (24, 24, 24))
        cv.box(cxi - 8, 122, 16, 18, (154, 156, 160))
        for yy in range(144, 150):
            cv.rect(cxi - 4, yy, 8, 1, (92, 94, 100))
        cv.line(cxi - 18, 108, cxi + 18, 108, (60, 62, 64))
        for sy in range(76, 140, 9):  # противоминный калибр по бортам
            cv.disc(5, sy, 1.8, (130, 134, 140))
            cv.disc(w - 3, sy, 1.8, (130, 134, 140))
        for yy in range(30, 64, 6):
            cv.rect(cxi - 1, yy, 2, 3, (110, 92, 70))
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
