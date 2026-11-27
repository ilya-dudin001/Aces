"""Процедурная генерация подстилающей поверхности уровня (numpy).

Карта строится в «мировых» координатах: wy=0 — начало уровня (низ экрана),
дальше по полёту wy растёт. Возвращается Surface, где верх соответствует
концу уровня, и низкодетальная карта материалов для расстановки врагов.
"""
import math
import random
import numpy as np
import pygame

from . import ground

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0

MAT_LAND, MAT_WATER, MAT_ROAD, MAT_FOREST, MAT_CITY = 0, 1, 2, 3, 4


def _hash(xi, yi, seed):
    h = (xi.astype(np.int64) * 374761393 + yi.astype(np.int64) * 668265263 + seed * 982451653) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def vnoise(x, y, seed=0):
    xi = np.floor(x)
    yi = np.floor(y)
    xf = (x - xi).astype(np.float32)
    yf = (y - yi).astype(np.float32)
    u = xf * xf * (3 - 2 * xf)
    v = yf * yf * (3 - 2 * yf)
    xi = xi.astype(np.int64)
    yi = yi.astype(np.int64)
    a = _hash(xi, yi, seed)
    b = _hash(xi + 1, yi, seed)
    c = _hash(xi, yi + 1, seed)
    d = _hash(xi + 1, yi + 1, seed)
    return (a + (b - a) * u) + ((c + (d - c) * u) - (a + (b - a) * u)) * v


def fbm(x, y, seed=0, octaves=4):
    s = np.zeros_like(x, dtype=np.float32)
    amp, tot = 1.0, 0.0
    for i in range(octaves):
        s += vnoise(x, y, seed + i * 31) * amp
        tot += amp
        x = x * 2.03
        y = y * 2.03
        amp *= 0.5
    return s / tot


def ramp(colors, v, X, Y, dither=0.8):
    cols = np.array(colors, dtype=np.uint8)
    n = len(colors)
    f = np.clip(v, 0, 1) * (n - 1) + (BAYER[Y % 4, X % 4] - 0.5) * dither
    idx = np.clip(np.round(f), 0, n - 1).astype(np.int32)
    return cols[idx]


class Terrain:
    def __init__(self, theme, length, width, seed=1):
        self.theme = theme
        self.length = length
        self.width = width
        self.seed = seed
        self.road_x = None
        self.rail_x = None
        self.river_x = None
        self.matmap = None  # [wy//4, x//4]
        self.surface = None
        self.water_mask = None


def _curve(Ys, base, amp1, per1, amp2, per2, phase):
    return base + amp1 * np.sin(Ys / per1 + phase) + amp2 * np.sin(Ys / per2 + phase * 1.7)


def generate(theme, length, width=288, seed=1):
    rnd = random.Random(seed)
    T = Terrain(theme, length, width, seed)
    Y, X = np.mgrid[0:length, 0:width]
    Yf = Y.astype(np.float32)
    Xf = X.astype(np.float32)
    img = np.zeros((length, width, 3), dtype=np.uint8)
    mat = np.zeros((length, width), dtype=np.uint8)
    ys = np.arange(length, dtype=np.float32)
    stamps = []  # (surface, x, wy)

    def put(mask, colors):
        img[mask] = colors[mask] if colors.ndim == 3 else colors

    h = fbm(Xf / 90, Yf / 90, seed, 4)
    det = fbm(Xf / 7, Yf / 7, seed + 5, 2)

    # ---------- базовые биомы ----------
    if theme in ("channel", "fjord"):
        if theme == "channel":
            # Суша появляется к концу уровня (побережье Франции) и островками
            coast = (Yf - length * 0.80) / 260.0
            landv = h + coast + np.clip((Xf - width * 0.85) / 300, 0, 1) * (Yf > length * 0.55)
            land = landv > 0.62
        else:
            # Фьорд: скалистые берега по краям, вода по центру
            edge = np.abs(Xf - width / 2 - 40 * np.sin(Yf / 260 + 1.3)) / (width / 2)
            landv = h * 0.6 + edge * 0.75
            land = landv > 0.72
        water = ~land
        depth = np.clip((0.62 - landv) * 3 if theme == "channel" else (0.72 - landv) * 3, 0, 1)
        if theme == "channel":
            sea = [(30, 56, 90), (36, 66, 104), (44, 78, 118), (54, 94, 132), (74, 120, 150)]
        else:
            sea = [(22, 40, 58), (28, 50, 70), (34, 60, 82), (44, 74, 96), (66, 100, 120)]
        # Зыбь: длинные косые гребни (единое направление ветра) + крупные пятна глубины
        warp = fbm(Xf / 34, Yf / 34, seed + 41, 3)
        ph = Xf * 0.17 + Yf * 0.36 + warp * 8.0
        swell = np.sin(ph)
        patches = fbm(Xf / 60, Yf / 60, seed + 43, 2)
        wv = 1 - depth + (det - 0.5) * 0.16 + swell * 0.07 + (patches - 0.5) * 0.35
        put(water, ramp(sea[::-1], 1 - wv, X, Y))
        face = water & (np.sin(ph + 0.55) > 0.86) & (vnoise(Xf / 7, Yf / 3.5, seed + 9) > 0.5)
        img[face] = np.clip(img[face].astype(np.int32) + 16, 0, 255).astype(np.uint8)
        trough = water & (np.sin(ph - 0.9) > 0.94)
        img[trough] = np.clip(img[trough].astype(np.int32) - 10, 0, 255).astype(np.uint8)
        caps = face & (vnoise(Xf / 2.2, Yf / 2.2, seed + 13) > 0.88)
        img[caps] = (196, 214, 226)
        core = caps & (vnoise(Xf / 1.3, Yf / 1.3, seed + 14) > 0.6)
        img[core] = (232, 240, 244)
        shallow = water & (landv > (0.6 if theme == "channel" else 0.7))
        img[shallow] = ramp([(70, 120, 140), (96, 150, 160)], det, X, Y)[shallow]
        foam = water & (landv > (0.615 if theme == "channel" else 0.715))
        img[foam] = (220, 230, 232)
        # полоса прибоя с разрывами
        surf_line = water & ~foam & (landv > (0.6 if theme == "channel" else 0.7)) & \
            (np.sin(landv * 260 + det * 6) > 0.4)
        img[surf_line] = (178, 206, 214)
        mat[water] = MAT_WATER
        T.water = water
        if theme == "channel":
            cliff = land & (landv < 0.66)
            img[cliff] = ramp([(196, 196, 186), (226, 224, 214), (240, 240, 234)], det, X, Y)[cliff]
            grass = land & ~cliff
            gcol = ramp([(70, 98, 50), (86, 116, 58), (104, 132, 66), (124, 146, 78)], h * 1.4 - 0.3 + det * 0.3, X, Y)
            img[grass] = gcol[grass]
            _fields(img, grass, Xf, Yf, X, Y, seed, det)
        else:
            rock = land
            hh = landv
            snow = (hh + det * 0.2) > 1.1
            img[rock] = ramp([(60, 64, 66), (82, 86, 88), (108, 112, 112), (140, 142, 140)],
                             (det - 0.3) + (hh - 0.72), X, Y)[rock]
            ridge = rock & (np.sin(det * 30) > 0.7)
            img[ridge] = np.clip(img[ridge].astype(np.int32) - 18, 0, 255).astype(np.uint8)
            img[rock & snow] = ramp([(196, 206, 214), (226, 232, 238), (246, 248, 250)], det, X, Y)[rock & snow]
            pines = rock & ~snow & (vnoise(Xf / 2.2, Yf / 2.2, seed + 3) > 0.7) & (hh < 0.9)
            img[pines] = (34, 52, 40)
    elif theme == "desert":
        dunes = h + 0.12 * np.sin(Xf * 0.08 + Yf * 0.14 + det * 7)
        col = ramp([(170, 134, 86), (190, 154, 100), (208, 174, 116), (222, 192, 136), (232, 208, 156)],
                   dunes * 1.3 - 0.15, X, Y)
        img[:] = col
        rip = np.sin(Xf * 0.6 + Yf * 0.35 + det * 12) > 0.8
        img[rip] = np.clip(img[rip].astype(np.int32) - 14, 0, 255).astype(np.uint8)
        rocks = vnoise(Xf / 5, Yf / 5, seed + 4) > 0.86
        img[rocks] = ramp([(120, 96, 70), (150, 120, 84)], det, X, Y)[rocks]
        scrub = (vnoise(Xf / 2, Yf / 2, seed + 8) > 0.93) & ~rocks
        img[scrub] = (110, 112, 66)
    elif theme == "winter":
        col = ramp([(178, 188, 202), (200, 208, 220), (220, 226, 234), (236, 240, 244), (248, 250, 252)],
                   h * 1.3 - 0.1 + det * 0.2, X, Y)
        img[:] = col
        forest = (fbm(Xf / 40, Yf / 40, seed + 11, 3) > 0.52)
        tn = vnoise(Xf / 2.6, Yf / 2.6, seed + 12)
        trees = forest & (tn > 0.45)
        img[trees] = ramp([(28, 44, 36), (40, 60, 46), (60, 80, 62)], tn, X, Y)[trees]
        snowy = trees & (vnoise(Xf / 1.3 - 0.4, Yf / 1.3 - 0.4, seed + 13) > 0.6)
        img[snowy] = (230, 236, 240)
        mat[forest] = MAT_FOREST
    elif theme in ("steppe", "normandy"):
        if theme == "steppe":
            base = [(124, 120, 62), (146, 138, 72), (168, 156, 84), (186, 170, 96)]
        else:
            base = [(62, 92, 44), (76, 106, 50), (92, 122, 58), (110, 136, 66)]
        img[:] = ramp(base, h * 1.4 - 0.2 + det * 0.3, X, Y)
        allm = np.ones_like(mat, dtype=bool)
        _fields(img, allm, Xf, Yf, X, Y, seed, det, steppe=(theme == "steppe"))
        fmask = fbm(Xf / 50, Yf / 50, seed + 21, 3) > (0.6 if theme == "normandy" else 0.66)
        _forest(img, fmask, Xf, Yf, X, Y, seed, dark=(theme == "normandy"))
        mat[fmask] = MAT_FOREST
    elif theme in ("industrial", "city"):
        ruin = theme == "city"
        img[:] = ramp([(86, 86, 76), (100, 100, 88), (114, 112, 98)], h + det * 0.3 - 0.2, X, Y)
        bw = 46
        bh = 40
        sx = (Xf + 6 * np.sin(Yf / 200)) % bw
        sy = Yf % bh
        street = (sx < 6) | (sy < 6)
        img[street] = ramp([(64, 64, 62), (76, 76, 72)], det, X, Y)[street]
        mat[~street] = MAT_CITY
        mat[street] = MAT_ROAD
        bx0 = int(rnd.random() * 10)
        for by in range(0, length, bh):
            for bxx in range(0, width + bw, bw):
                if rnd.random() < 0.12:
                    continue
                x0 = bxx + 7 + bx0 % 3
                y0 = by + 7
                if ruin and rnd.random() < 0.45:
                    for _ in range(3):
                        stamps.append((ground.crater(rnd.randint(4, 8), rnd.randint(0, 99)),
                                       x0 + rnd.randint(0, 28), y0 + rnd.randint(0, 24)))
                    continue
                if not ruin and rnd.random() < 0.35:
                    stamps.append((ground.factory(), x0 - 4, y0 - 2))
                    continue
                for k in range(rnd.randint(2, 4)):
                    stamps.append((ground.house(rnd.randint(0, 999), "green"),
                                   x0 + rnd.randint(0, 22), y0 + rnd.randint(0, 18)))
        if ruin:
            rub = vnoise(Xf / 3, Yf / 3, seed + 31) > 0.72
            img[rub & ~street] = ramp([(70, 64, 58), (110, 100, 90), (140, 130, 116)], det, X, Y)[rub & ~street]
    # ---------- реки, дороги, железные дороги ----------
    if theme in ("normandy", "industrial", "steppe", "winter"):
        if theme in ("normandy", "industrial"):
            rx = _curve(ys, width * rnd.uniform(0.3, 0.7), 60, 210, 26, 77, rnd.random() * 6)
            rw = 16 if theme == "industrial" else 11
            T.river_x = rx
            d = np.abs(Xf - rx[:, None])
            riv = d < rw
            bank = (d < rw + 2) & ~riv
            img[bank] = (128, 120, 88) if theme != "winter" else (200, 206, 214)
            img[riv] = ramp([(44, 72, 92), (54, 86, 106), (66, 100, 120)], det + (rw - d) / rw * 0.4, X, Y)[riv]
            mat[riv] = MAT_WATER
        rx = _curve(ys, width * rnd.uniform(0.35, 0.65), 50, 170, 20, 61, rnd.random() * 6)
        T.road_x = rx
        d = np.abs(Xf - rx[:, None])
        road = d < 4
        roadedge = (d < 5) & ~road
        if theme == "winter":
            img[roadedge] = (150, 150, 146)
            img[road] = ramp([(120, 116, 110), (140, 136, 128)], det, X, Y)[road]
        elif theme == "industrial":
            img[roadedge] = (50, 50, 50)
            img[road] = (70, 70, 70)
            dash = road & (np.abs(Xf - rx[:, None]) < 0.6) & ((Yf % 10) < 5)
            img[dash] = (200, 196, 170)
        else:
            img[roadedge] = (96, 86, 62)
            img[road] = ramp([(140, 122, 90), (156, 138, 104), (170, 152, 116)], det, X, Y)[road]
            rut = road & (np.abs(np.abs(Xf - rx[:, None]) - 2) < 0.5)
            img[rut] = (120, 104, 76)
        mat[road] = MAT_ROAD
        # Мосты через реку
        if T.river_x is not None:
            cross = np.where(np.abs(rx - T.river_x) < 6)[0]
            for wy in cross[::30]:
                for yy in range(max(0, wy - 6), min(length, wy + 7)):
                    x0 = int(rx[yy]) - 5
                    img[yy, max(0, x0):min(width, x0 + 11)] = (110, 100, 86)
    if theme in ("industrial", "steppe", "normandy", "desert"):
        rlx = _curve(ys, width * rnd.choice((0.2, 0.8)), 24, 300, 10, 97, rnd.random() * 6)
        T.rail_x = rlx
        d = Xf - rlx[:, None]
        bed = np.abs(d) < 4
        img[bed] = (104, 96, 84) if theme != "desert" else (150, 130, 100)
        sleep = bed & (np.abs(d) < 3.5) & ((Yf % 3) == 0)
        img[sleep] = (78, 62, 46)
        rails = (np.abs(np.abs(d) - 2) < 0.5)
        img[rails] = (150, 150, 156)
    # ---------- воронки на поле боя ----------
    nc = {"steppe": 160, "normandy": 70, "city": 220, "industrial": 90, "desert": 60, "winter": 60}.get(theme, 0)
    for _ in range(nc * length // 4000):
        stamps.append((ground.crater(rnd.randint(3, 7), rnd.randint(0, 99)),
                       rnd.randint(0, width), rnd.randint(0, length)))
    # Деревни у дорог
    if T.road_x is not None and theme in ("normandy", "steppe", "winter", "desert"):
        th = {"winter": "winter", "desert": "desert"}.get(theme, "green")
        for wy in range(300, length - 200, rnd.randint(500, 800)):
            for k in range(rnd.randint(3, 7)):
                yy = wy + rnd.randint(-50, 50)
                if not (0 <= yy < length):
                    continue
                side = rnd.choice((-1, 1))
                xx = int(T.road_x[yy] + side * rnd.randint(9, 34))
                stamps.append((ground.house(rnd.randint(0, 999), th), xx - 8, yy))

    # ---------- в Surface ----------
    img = img[::-1]  # верх картинки = конец уровня
    surf = pygame.surfarray.make_surface(np.ascontiguousarray(img.transpose(1, 0, 2)))
    for s, x, wy in stamps:
        sy = length - 1 - wy - s.get_height()
        surf.blit(ground.shadow_of(s, 70), (x + 2, sy + 2))
        surf.blit(s, (x, sy))
    T.surface = surf
    T.matmap = mat[::4, ::4].copy()
    # маска воды для анимированных бликов (белое — вода)
    wm = getattr(T, "water", None)
    if wm is None:
        wm = mat == MAT_WATER
    if wm.any():
        m = np.zeros((length, width, 3), dtype=np.uint8)
        m[wm] = 255
        m = m[::-1]
        T.water_mask = pygame.surfarray.make_surface(np.ascontiguousarray(m.transpose(1, 0, 2)))
    else:
        T.water_mask = None
    return T


def _fields(img, mask, Xf, Yf, X, Y, seed, det, steppe=False):
    fw = 52.0
    fh = 38.0
    wx = Xf + 10 * np.sin(Yf / 90 + seed)
    px = wx / fw
    py = Yf / fh + 0.3 * np.sin(Xf / 70)
    pid = _hash(np.floor(px).astype(np.int64), np.floor(py).astype(np.int64), seed + 7)
    if steppe:
        crops = [(176, 160, 84), (196, 176, 96), (150, 140, 70), (132, 118, 70), (186, 150, 80)]
    else:
        crops = [(96, 126, 56), (130, 140, 66), (176, 160, 88), (120, 98, 62), (82, 112, 50), (150, 150, 80)]
    cols = np.array(crops, dtype=np.int32)
    idx = (pid * len(crops)).astype(np.int32) % len(crops)
    c = cols[idx]
    stripes = np.where(pid > 0.5, np.sin(Xf * 1.4), np.sin(Yf * 1.4)) > 0.4
    c = c + np.where(stripes, -12, 0)[..., None] + ((det - 0.5) * 30).astype(np.int32)[..., None]
    sel = mask & (pid > 0.18)
    img[sel] = np.clip(c[sel], 0, 255).astype(np.uint8)
    fx = px - np.floor(px)
    fy = py - np.floor(py)
    if not steppe:
        hedge = mask & ((fx < 0.05) | (fy < 0.06))
        tn = vnoise(Xf / 1.7, Yf / 1.7, seed + 2)
        img[hedge] = ramp([(34, 56, 30), (46, 72, 36), (62, 92, 44)], tn, X, Y)[hedge]


def _forest(img, mask, Xf, Yf, X, Y, seed, dark=False):
    n1 = vnoise(Xf / 2.4, Yf / 2.4, seed + 41)
    n2 = vnoise(Xf / 2.4 - 0.35, Yf / 2.4 - 0.35, seed + 41)
    light = n2 - n1
    if dark:
        cols = [(26, 44, 26), (36, 58, 32), (50, 76, 40), (70, 98, 52)]
    else:
        cols = [(60, 66, 36), (80, 88, 44), (100, 108, 54), (124, 128, 66)]
    v = 0.5 + light * 2.2 + (n1 - 0.5) * 0.4
    c = ramp(cols, v, X, Y)
    img[mask] = c[mask]
