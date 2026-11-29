"""Процедурные воксельные объекты окружения и наземные юниты.

Масштабы (мировая единица = 1 px текущей игры):
  PROP = 1.0   — деревья, дома, мосты, укрепления;
  UNIT = 2/3   — техника (как у самолётов, tools.voxel.planes3d.VS).
Пивот каждой модели — центр основания (z = 0 — уровень земли).
"""
import math
import random

import numpy as np

from aces.util import shade, vnoise

from .vox import Grid, Palette

PROP = 1.0
UNIT = 2.0 / 3.0


def _grid(nx, ny, nz, size):
    return Grid(nx, ny, nz, size, (-nx * size / 2, -ny * size / 2, 0.0), Palette())


def _ellipsoid(g, cx, cy, cz, rx, ry, rz, color_fn):
    nx, ny, nz = g.shape
    for i in range(max(0, int(cx - rx - 1)), min(nx, int(cx + rx + 2))):
        for j in range(max(0, int(cy - ry - 1)), min(ny, int(cy + ry + 2))):
            for k in range(max(0, int(cz - rz - 1)), min(nz, int(cz + rz + 2))):
                d = ((i + 0.5 - cx) / rx) ** 2 + ((j + 0.5 - cy) / ry) ** 2 + ((k + 0.5 - cz) / rz) ** 2
                if d <= 1.0:
                    c = color_fn(i, j, k, d)
                    if c is not None:
                        g.v[i, j, k] = g.pal.get(c)


# ------------------------------------------------------------------
# ДЕРЕВЬЯ
# ------------------------------------------------------------------
LEAF = [(58, 98, 40), (72, 116, 46), (88, 134, 52), (108, 150, 60)]
LEAF_DARK = [(40, 74, 34), (52, 88, 38), (66, 104, 44), (84, 122, 52)]
TRUNK = (96, 70, 46)


def tree(seed, size=1.0, dark=False):
    """Лиственное дерево: ствол и 1–2 яруса кубической кроны.

    Строится сразу в размере сцены (воксель 1 ед.), оттенки идут слоями по высоте —
    так грани сливаются и дерево стоит ~200–400 треугольников (их в кадре тысячи)."""
    rnd = random.Random(seed)
    pal = LEAF_DARK if dark else LEAF
    r = (2.8 + rnd.random() * 1.1) * size
    h = 2 + int(rnd.random() * 2 * size)
    n = int(2 * r + 4)
    nz = int(h + 2.4 * r + 3)
    g = _grid(n, n, nz, PROP)
    c = n / 2
    g.box(int(c), int(c), 0, int(c) + 1, int(c) + 1, h + 2, TRUNK)
    tiers = 1 if rnd.random() < 0.35 else 2
    for t in range(tiers):
        tr = r * (1.0 - 0.3 * t)
        cz = h + tr * 0.85 + t * r * 0.8
        ox, oy = rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6)

        def col(i, j, k, d, cz=cz, tr=tr):
            if d > 0.86 and vnoise(i * 0.9 + seed, j * 0.9 + k * 0.7, seed) < 0.3:
                return None          # чуть неровный край кроны
            up = (k + 0.5 - (cz - tr * 0.8)) / (tr * 1.6)
            return pal[int(max(0, min(3, up * 3.4)))]
        _ellipsoid(g, c + ox, c + oy, cz, tr, tr, tr * 0.8, col)
    return g.trim_base()


def bush(seed):
    rnd = random.Random(seed)
    r = 1.8 + rnd.random() * 1.2
    n = int(2 * r + 3)
    g = _grid(n, n, int(2 * r + 2), PROP)
    _ellipsoid(g, n / 2, n / 2, r * 0.7, r, r, r * 0.7, lambda i, j, k, d: LEAF[min(3, max(0, int(k * 1.2)))])
    return g.trim_base()


# ------------------------------------------------------------------
# ПОСТРОЙКИ
# ------------------------------------------------------------------
ROOFS = [(170, 70, 46), (150, 62, 44), (184, 92, 56), (128, 70, 52)]
WALLS = [(214, 204, 180), (196, 184, 160), (180, 172, 158), (222, 214, 196)]
STONE = (150, 144, 132)
WINDOW = (44, 52, 60)
DOOR = (92, 62, 40)


def _gable_roof(g, x0, y0, x1, y1, z0, roof_col, along_y=True):
    """Двускатная крыша над [x0,x1)×[y0,y1) с выносом 1 и коньком вдоль длинной стороны."""
    span = (x1 - x0) if along_y else (y1 - y0)
    steps = (span + 2) // 2
    for s in range(steps + 1):
        z = z0 + s
        if along_y:
            xa, xb = x0 - 1 + s, x1 + 1 - s
            ya, yb = y0 - 1, y1 + 1
        else:
            xa, xb = x0 - 1, x1 + 1
            ya, yb = y0 - 1 + s, y1 + 1 - s
        if xa >= xb or ya >= yb:
            break
        rc = shade(roof_col, 1.0 - 0.06 * (s % 2))
        if (xb - xa) <= 2 or (yb - ya) <= 2:
            rc = shade(roof_col, 0.8)        # конёк
        g.box(xa, ya, z, xb, yb, z + 1, rc)
    # фронтоны
    for s in range(steps):
        z = z0 + s
        if along_y:
            xa, xb = x0 + s, x1 - s
            if xa < xb:
                g.box(xa, y0, z, xb, y0 + 1, z + 1, g._wall)
                g.box(xa, y1 - 1, z, xb, y1, z + 1, g._wall)
        else:
            ya, yb = y0 + s, y1 - s
            if ya < yb:
                g.box(x0, ya, z, x0 + 1, yb, z + 1, g._wall)
                g.box(x1 - 1, ya, z, x1, yb, z + 1, g._wall)
    return z0 + steps


def _walls(g, x0, y0, x1, y1, h, wall, rnd, door=True):
    g._wall = wall
    for z in range(h):
        for x in range(x0, x1):
            for y in range(y0, y1):
                edge = x in (x0, x1 - 1) or y in (y0, y1 - 1)
                if not edge:
                    continue
                c = wall
                if z == 0:
                    c = shade(STONE, 0.9)
                elif vnoise(x * 0.8, y * 0.8 + z * 1.3, 5) > 0.72:
                    c = shade(wall, 0.92)
                corner = x in (x0, x1 - 1) and y in (y0, y1 - 1)
                if not corner and z in (2, 3) and h >= 4:
                    along = (y - y0) if x in (x0, x1 - 1) else (x - x0)
                    if along % 3 == 1 and z == 2 or (z == 3 and along % 3 == 1 and h >= 5):
                        c = WINDOW
                g.set(x, y, z, c)
    if door:
        cx = (x0 + x1) // 2
        g.set(cx, y0, 1, DOOR)
        g.set(cx, y0, 2, DOOR)
    g.box(x0 + 1, y0 + 1, 0, x1 - 1, y1 - 1, h, shade(wall, 0.7))  # заполнение (не видно)


def house(seed):
    rnd = random.Random(seed)
    w = rnd.randint(7, 10)
    d = rnd.randint(10, 15)
    h = rnd.randint(4, 5)
    n = max(w, d) + 8
    g = _grid(n + 6, n + 6, h + w + 6, PROP)
    x0, y0 = (n + 6 - w) // 2, (n + 6 - d) // 2
    wall = rnd.choice(WALLS)
    roof = rnd.choice(ROOFS)
    _walls(g, x0, y0, x0 + w, y0 + d, h, wall, rnd)
    top = _gable_roof(g, x0, y0, x0 + w, y0 + d, h, roof, along_y=True)
    # пристройка буквой Г
    if rnd.random() < 0.45:
        ew, ed = rnd.randint(5, 7), rnd.randint(5, 7)
        ex0 = x0 + w
        ey0 = y0 + rnd.randint(0, d - ed)
        _walls(g, ex0, ey0, ex0 + ew, ey0 + ed, h - 1, wall, rnd, door=False)
        _gable_roof(g, ex0, ey0, ex0 + ew, ey0 + ed, h - 1, shade(roof, 0.95), along_y=False)
    # труба
    cy = y0 + (2 if rnd.random() < 0.5 else d - 3)
    g.box(x0 + w // 2 + 1, cy, h, x0 + w // 2 + 3, cy + 2, top + 2, shade(STONE, 0.8))
    g.set(x0 + w // 2 + 1, cy, top + 2, (40, 40, 40))
    return g.trim_base()


def barn(seed):
    rnd = random.Random(seed)
    w, d, h = rnd.randint(8, 10), rnd.randint(14, 18), 4
    g = _grid(w + 8, d + 8, h + w + 4, PROP)
    x0, y0 = 4, 4
    wood = (120, 86, 56)
    _walls(g, x0, y0, x0 + w, y0 + d, h, wood, rnd)
    _gable_roof(g, x0, y0, x0 + w, y0 + d, h, (104, 100, 96), along_y=True)
    return g.trim_base()


def church(seed):
    rnd = random.Random(seed)
    w, d, h = 10, 20, 7
    g = _grid(w + 10, d + 18, 40, PROP)
    x0, y0 = 5, 12
    wall = (206, 196, 172)
    _walls(g, x0, y0, x0 + w, y0 + d, h, wall, rnd)
    _gable_roof(g, x0, y0, x0 + w, y0 + d, h, (112, 104, 100), along_y=True)
    # колокольня
    tx0, ty0 = x0 + 2, y0 - 6
    th = 17
    for z in range(th):
        for x in range(tx0, tx0 + 6):
            for y in range(ty0, ty0 + 6):
                if x in (tx0, tx0 + 5) or y in (ty0, ty0 + 5):
                    c = wall if z > 0 else STONE
                    if z in (12, 13) and (x - tx0 in (2, 3) or y - ty0 in (2, 3)):
                        c = WINDOW
                    g.set(x, y, z, c)
    g.box(tx0 + 1, ty0 + 1, 0, tx0 + 5, ty0 + 5, th, shade(wall, 0.7))
    for s in range(7):      # шпиль
        a = s // 2
        g.box(tx0 + a - (1 if s == 0 else 0), ty0 + a - (1 if s == 0 else 0), th + s,
              tx0 + 6 - a + (1 if s == 0 else 0), ty0 + 6 - a + (1 if s == 0 else 0), th + s + 1,
              (170, 72, 48) if s < 6 else (220, 190, 60))
    g.box(tx0 + 2, ty0 + 2, th + 7, tx0 + 4, ty0 + 4, th + 9, (220, 190, 60))
    return g.trim_base()


def bridge(length, width=8):
    """Каменный арочный мост вдоль оси y (длина length), настил на высоте 5."""
    g = _grid(width + 2, length, 9, PROP)
    deck = 5
    stone = (168, 160, 146)
    for y in range(length):
        for x in range(width + 2):
            edge = x in (0, width + 1)
            for z in range(deck + (2 if edge else 1)):
                # арки: пролёты по 12, опоры по 4
                py = (y - 2) % 16
                arch = 4 <= py < 16 and z < deck - 1 and \
                    (((py - 10) / 6.0) ** 2 + ((z + 0.5) / (deck - 0.5)) ** 2) <= 1.0
                if arch:
                    continue
                c = stone
                if z == deck and not edge:
                    c = (150, 130, 100)            # настил
                elif edge and z == deck + 1 and y % 3 == 0:
                    c = shade(stone, 0.85)
                elif vnoise(x * 0.7 + y, z * 1.1, 9) > 0.7:
                    c = shade(stone, 0.9)
                g.set(x, y, z, c)
    return g.trim_base()


def sandbag_ring(r=7):
    n = 2 * r + 4
    g = _grid(n, n, 4, PROP)
    c = n / 2
    for i in range(n):
        for j in range(n):
            d = math.hypot(i + 0.5 - c, j + 0.5 - c)
            if r - 2.2 <= d <= r:
                ang = math.atan2(j + 0.5 - c, i + 0.5 - c)
                if abs(ang + math.pi / 2) < 0.28:
                    continue  # проход
                for z in range(3 if d < r - 1 else 2):
                    seam = int((ang + math.pi) * r / 1.6 + z) % 2
                    g.set(i, j, z, (176, 158, 112) if seam else (156, 140, 98))
            elif d < r - 2.2:
                g.set(i, j, 0, (120, 104, 76))
    return g.trim_base()


def flak38():
    """Зенитная пушка (масштаб UNIT) — ставится в центр кольца из мешков."""
    g = _grid(18, 18, 14, UNIT)
    gray = (92, 98, 84)
    g.box(4, 8, 0, 14, 10, 1, shade(gray, 0.8))
    g.box(8, 4, 0, 10, 14, 1, shade(gray, 0.8))
    g.box(6, 6, 1, 12, 12, 3, gray)
    g.box(7, 6, 3, 11, 11, 7, shade(gray, 0.9))   # щит и люлька
    g.box(6, 10, 3, 12, 11, 8, shade(gray, 1.1))
    for t in range(12):
        g.set(9, 9 + t, 6 + t // 2, (60, 62, 58))   # ствол вверх-вперёд
    return g.trim_base()


DUNKELGELB = (190, 166, 104)
OLIVGRUN = (92, 100, 62)


def panzer4(seed=1):
    """Pz.IV в масштабе UNIT: гусеницы с катками, корпус, башня, длинный ствол."""
    g = _grid(20, 40, 12, UNIT)
    x0, x1, y0, y1 = 3, 17, 6, 34

    def camo(x, y, z):
        return OLIVGRUN if vnoise(x * 0.25 + seed, y * 0.25, seed) > 0.62 else DUNKELGELB
    for y in range(y0, y1):
        for x in (x0, x0 + 1, x0 + 2, x1 - 3, x1 - 2, x1 - 1):
            for z in range(0, 3):
                c = (52, 50, 46)
                if z == 1 and (y - y0) % 4 == 1 and x in (x0 + 2, x1 - 3):
                    c = (84, 84, 78)       # катки
                if z == 2 and y % 2 == 0:
                    c = (64, 62, 56)
                g.set(x, y, z, c)
    for y in range(y0 + 1, y1 - 1):
        for x in range(x0 + 1, x1 - 1):
            for z in range(2, 5):
                if z == 4 and (y < y0 + 3 or y > y1 - 4):
                    continue
                g.set(x, y, z, camo(x, y, z))
    for y in range(y0 + 3, y0 + 8):       # решётки МТО
        for x in range(x0 + 4, x1 - 4):
            if y % 2 == 0:
                g.set(x, y, 4, (70, 66, 50))
    g.box(x0 + 3, y0 + 12, 5, x1 - 3, y0 + 23, 8, DUNKELGELB)   # башня
    for y in range(y0 + 12, y0 + 23):
        for x in range(x0 + 3, x1 - 3):
            for z in range(5, 8):
                g.set(x, y, z, camo(x, y, z))
    g.box(x0 + 5, y0 + 14, 8, x0 + 8, y0 + 17, 9, shade(DUNKELGELB, 0.85))     # люк
    g.box(9, y0 + 23, 6, 11, y1 + 5, 7, (78, 76, 60))                          # ствол
    g.box(8, y1 + 4, 5, 12, y1 + 6, 8, (66, 64, 52))                           # дульный тормоз
    g.box(x0, y0 + 2, 3, x0 + 1, y1 - 2, 5, shade(DUNKELGELB, 0.9))            # экраны
    g.box(x1 - 1, y0 + 2, 3, x1, y1 - 2, 5, shade(DUNKELGELB, 0.9))
    return g.trim_base()


def radar():
    """Радар «Вюрцбург-Ризе»: решётчатая опора и наклонная чаша."""
    g = _grid(30, 30, 34, PROP)
    steel = (120, 124, 120)
    for z in range(16):
        w = 7 - z // 4
        for x, y in ((15 - w, 15 - w), (15 + w, 15 - w), (15 - w, 15 + w), (15 + w, 15 + w)):
            g.set(x, y, z, steel)
        if z % 4 == 0:
            for t in range(-w, w + 1):
                for x, y in ((15 + t, 15 - w), (15 + t, 15 + w), (15 - w, 15 + t), (15 + w, 15 + t)):
                    g.set(x, y, z, shade(steel, 0.85))
    g.box(13, 13, 16, 18, 18, 19, (90, 94, 90))
    # чаша: сферический сегмент, наклонённый к небу
    R = 11
    tilt = math.radians(35)
    for i in range(30):
        for j in range(30):
            for k in range(18, 34):
                x, y, z = i + 0.5 - 15.5, j + 0.5 - 15.5, k + 0.5 - 25
                yr = y * math.cos(tilt) - z * math.sin(tilt)
                zr = y * math.sin(tilt) + z * math.cos(tilt)
                if x * x + yr * yr <= R * R:
                    bowl = (x * x + yr * yr) / (4 * R)
                    if abs(zr - bowl) < 1.1:
                        c = (176, 180, 176) if (int(abs(x)) + int(abs(yr))) % 4 else (140, 144, 140)
                        g.set(i, j, k, c)
    g.set(15, 15 + 5, 30, (220, 60, 50))
    return g.trim_base()


def truck(seed=2):
    """Грузовик Opel Blitz (UNIT): кабина, капот, кузов с тентом и рёбрами."""
    g = _grid(16, 34, 12, UNIT)
    x0, x1 = 3, 13
    body = (98, 104, 82)
    canvas = (150, 140, 108)
    for y in (5, 6, 11, 12, 24, 25):          # колёса
        for x in (x0 - 1, x1):
            g.box(x, y, 0, x + 1, y + 1, 3, (40, 40, 38))
    g.box(x0, 3, 1, x1, 30, 2, (60, 60, 56))   # рама
    g.box(x0 + 1, 25, 2, x1 - 1, 31, 5, body)  # капот
    g.box(x0, 26, 5, x1, 27, 6, shade(body, 0.8))
    g.box(x0, 20, 2, x1, 25, 8, body)          # кабина
    g.box(x0 + 1, 24, 6, x1 - 1, 25, 8, (60, 76, 96))   # лобовое стекло
    g.box(x0, 3, 2, x1, 19, 4, shade(body, 0.9))        # борта кузова
    for y in range(3, 19):
        for x in range(x0, x1):
            k = 4 + int(2.6 * math.sin(math.pi * (x - x0 + 0.5) / (x1 - x0)))
            for z in range(4, k + 1):
                if z == k or x in (x0, x1 - 1):
                    g.set(x, y, z, shade(canvas, 0.86) if y % 4 == 0 else canvas)
    return g.trim_base()


def halftrack(seed=3):
    """Бронетранспортёр Sd.Kfz. 251 (UNIT): передние колёса, гусеницы, открытый корпус."""
    g = _grid(16, 36, 10, UNIT)
    x0, x1 = 3, 13
    base = DUNKELGELB
    for y in (28, 29):
        for x in (x0 - 1, x1):
            g.box(x, y, 0, x + 1, y + 1, 3, (40, 40, 38))
    for y in range(4, 22):
        for x in (x0, x0 + 1, x1 - 2, x1 - 1):
            g.box(x, y, 0, x + 1, y + 1, 2, (84, 84, 78) if (y % 3 == 1 and z_ok(x, x0, x1)) else (52, 50, 46))
    for y in range(3, 33):
        for x in range(x0, x1):
            w = 1 if y > 26 else 0
            if x < x0 + w or x >= x1 - w:
                continue
            top = 5 if y < 26 else 4
            for z in range(2, top + 1):
                inside = x0 + 1 < x < x1 - 2 and 5 < y < 24 and z >= 3
                if inside:
                    continue
                c = OLIVGRUN if vnoise(x * 0.3 + seed, y * 0.3, seed) > 0.64 else base
                g.set(x, y, z, c)
    g.box(x0 + 2, 6, 2, x1 - 2, 23, 3, (70, 66, 54))       # пол десанта
    g.box(7, 20, 5, 9, 22, 7, (60, 62, 58))               # пулемёт со щитком
    return g.trim_base()


def z_ok(x, x0, x1):
    return x in (x0 + 1, x1 - 2)


def bunker(seed=4):
    """ДОТ (PROP): бетонный каземат с амбразурой и маскировкой дёрном."""
    g = _grid(22, 22, 8, PROP)
    con = (150, 148, 138)
    for x in range(3, 19):
        for y in range(3, 19):
            d = max(abs(x - 10.5), abs(y - 10.5))
            h = 5 if d < 6 else (4 if d < 7 else 3)
            for z in range(h):
                c = con if vnoise(x * 0.6, y * 0.6 + z, seed) < 0.75 else shade(con, 0.88)
                g.set(x, y, z, c)
            if d < 5 and vnoise(x * 0.4, y * 0.4, seed + 1) > 0.45:
                g.set(x, y, h, (84, 110, 56))          # дёрн на крыше
    g.box(7, 18, 2, 14, 19, 3, (30, 30, 30))          # амбразура
    g.box(9, 19, 1, 12, 21, 2, shade(con, 0.8))
    return g.trim_base()


def crater(r=6.0, seed=0):
    """Воронка (PROP): выжженное дно, светлый бруствер и комья земли вокруг. Ставится на землю."""
    rnd = random.Random(seed)
    n = int(2 * r + 6)
    g = _grid(n, n, 2, PROP)
    c = n / 2
    for i in range(n):
        for j in range(n):
            d = math.hypot(i + 0.5 - c, j + 0.5 - c) / r
            d += (vnoise(i * 0.6 + seed, j * 0.6, seed) - 0.5) * 0.25
            if d < 0.62:
                g.set(i, j, 0, (52, 42, 34) if d < 0.4 else (74, 58, 44))
            elif d < 0.95:
                g.set(i, j, 0, (128, 102, 72))
                if d < 0.85 and rnd.random() < 0.55:
                    g.set(i, j, 1, (140, 112, 80))
            elif d < 1.35 and rnd.random() < 0.18:
                g.set(i, j, 0, (110, 88, 62))
    return g.trim_base()


def cloud(seed=0, size=1.0):
    """Кучевое облако из кубов (воксель 2 ед.): плоское дно, бугристая белая шапка."""
    rnd = random.Random(seed)
    nx, ny = int(26 * size), int(18 * size)
    g = Grid(nx, ny, 10, 2.0, (-nx, -ny, 0.0), Palette())
    blobs = [(rnd.uniform(0.25, 0.75) * nx, rnd.uniform(0.3, 0.7) * ny, rnd.uniform(4, 7) * size)
             for _ in range(5 + int(3 * size))]
    for i in range(nx):
        for j in range(ny):
            h = 0.0
            for bx, by, br in blobs:
                d = math.hypot(i + 0.5 - bx, (j + 0.5 - by) * 1.3)
                if d < br:
                    h = max(h, (br - d) / br * 9 * size ** 0.5)
            h += (vnoise(i * 0.5 + seed, j * 0.5, seed) - 0.5) * 1.5
            top = int(min(9, h))
            for k in range(top):
                col = (246, 248, 250) if k >= top - 1 else ((226, 230, 236) if k > 1 else (200, 206, 216))
                g.set(i, j, k, col)
    return g.trim_base()


def shadow_proxy(g, k=2, fill=3):
    """Грубая копия модели для теней: блоки k×k×k, занятые хотя бы fill вокселями.

    Тень от кроны из крупных кубов неотличима от детальной, а треугольников в 5–8 раз меньше."""
    nx, ny, nz = g.shape
    px, py, pz = (-nx) % k, (-ny) % k, (-nz) % k
    occ = np.pad(g.v > 0, ((0, px), (0, py), (0, pz)))
    X, Y, Z = occ.shape
    blk = occ.reshape(X // k, k, Y // k, k, Z // k, k).sum((1, 3, 5)) >= fill
    out = Grid(1, 1, 1, g.size * k, g.origin, Palette())
    out.v = np.where(blk, out.pal.get((60, 90, 40)), 0).astype(np.int32)
    return out


def _trim_base(self):
    """Обрезает пустоту и ставит пивот в центр основания."""
    occ = np.argwhere(self.v > 0)
    lo, hi = occ.min(0), occ.max(0) + 1
    lo[2] = 0
    self.v = self.v[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].copy()
    nx, ny, _ = self.v.shape
    self.origin = (-nx * self.size / 2, -ny * self.size / 2, 0.0)
    return self


Grid.trim_base = _trim_base
