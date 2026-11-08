"""Спрайты эффектов: взрывы, дым, снаряды, бонусы, облака."""
import math
import random
import pygame

from ..util import shade, hash2, vnoise, fbm

FIRE = [(255, 255, 230), (255, 236, 140), (255, 190, 70), (240, 120, 40), (190, 60, 30),
        (110, 50, 34), (70, 60, 56), (48, 44, 44)]


def explosion_frames(R=12, n=10, seed=0):
    frames = []
    S = int(R * 2 + 4)
    c = S / 2
    for i in range(n):
        t = i / (n - 1)
        surf = pygame.Surface((S, S), pygame.SRCALPHA)
        r = R * (0.35 + 0.65 * math.sqrt(t))
        for y in range(S):
            for x in range(S):
                dx, dy = x + 0.5 - c, y + 0.5 - c
                d = math.hypot(dx, dy)
                nz = vnoise(x * 0.35 + seed, y * 0.35 + i * 0.2, seed + 5)
                dd = d / max(1.0, r) + (nz - 0.5) * 0.55
                if dd > 1.0:
                    continue
                # уровень «жара» — падает со временем и к краю
                heat = (1 - dd) * (1.25 - t * 1.25) + (nz - 0.5) * 0.3
                if t > 0.55 and hash2(x, y, i + seed) < (t - 0.55) * 1.6:
                    continue
                if heat > 0.85:
                    col = FIRE[0]
                elif heat > 0.62:
                    col = FIRE[1]
                elif heat > 0.42:
                    col = FIRE[2]
                elif heat > 0.24:
                    col = FIRE[3]
                elif heat > 0.1:
                    col = FIRE[4]
                elif heat > -0.1:
                    col = FIRE[5]
                elif heat > -0.35:
                    col = FIRE[6]
                else:
                    col = FIRE[7]
                if heat < 0.1:
                    col = shade(col, 1.0 + (-(dx + dy) / (r * 3)))
                a = 255 if heat > -0.2 else 220
                surf.set_at((x, y), (*col, a))
        frames.append(surf)
    return frames


def smoke_frames(R=5, n=6, dark=True):
    frames = []
    S = R * 2 + 3
    base = (70, 66, 64) if dark else (200, 200, 196)
    for i in range(n):
        t = i / (n - 1)
        surf = pygame.Surface((S, S), pygame.SRCALPHA)
        r = R * (0.5 + 0.5 * t)
        for y in range(S):
            for x in range(S):
                dx, dy = x + 0.5 - S / 2, y + 0.5 - S / 2
                d = math.hypot(dx, dy) / r + (hash2(x, y, i) - 0.5) * 0.3
                if d < 1:
                    f = 1.15 - (dx + dy) / (r * 3)
                    a = int(200 * (1 - t) * (1 - d * 0.3))
                    surf.set_at((x, y), (*shade(base, f), max(0, a)))
        frames.append(surf)
    return frames


def splash_frames(n=6):
    frames = []
    for i in range(n):
        t = i / (n - 1)
        S = 20
        surf = pygame.Surface((S, S), pygame.SRCALPHA)
        r = 3 + 7 * t
        for k in range(14):
            a = k / 14 * math.pi * 2
            for rr in (r, r - 1.5):
                x = S / 2 + math.cos(a) * rr
                y = S / 2 + math.sin(a) * rr
                surf.set_at((int(x), int(y)), (230, 240, 250, int(255 * (1 - t))))
        if t < 0.5:
            pygame.draw.circle(surf, (255, 255, 255, 200), (S // 2, S // 2), int(3 * (1 - t * 2)) + 1)
        frames.append(surf)
    return frames


def _grid_surface(rows, pal):
    h = len(rows)
    w = len(rows[0])
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                s.set_at((x, y), pal[ch])
    return s


def bullets():
    """Словарь спрайтов снарядов."""
    B = {}
    B["mg"] = _grid_surface([".w.", "wWw", "yWy", ".y.", ".y.", ".o.", ".o."],
                            {"W": (255, 255, 255), "w": (255, 250, 210), "y": (255, 226, 110),
                             "o": (240, 160, 50, 170)})
    B["mg2"] = _grid_surface(["W", "w", "y", "y", "o"],
                             {"W": (255, 255, 255), "w": (255, 250, 210), "y": (255, 230, 120),
                              "o": (240, 170, 60, 160)})
    B["cannon"] = _grid_surface([".ww.", "wyyw", "yyyy", ".oo.", ".oo.", "..r."],
                                {"w": (255, 255, 230), "y": (255, 210, 90), "o": (240, 130, 40, 220),
                                 "r": (200, 70, 30, 150)})
    B["laser"] = _grid_surface([".c.", "cwc", "cwc", "cwc", ".c.", ".c."],
                               {"w": (240, 255, 255), "c": (120, 220, 255, 220)})
    B["rocket"] = _grid_surface(["..w..", ".rgr.", ".ggg.", ".ggg.", ".ggg.", "kgggk", "k.y.k", "..o.."],
                                {"w": (230, 230, 230), "r": (200, 50, 40), "g": (120, 126, 110),
                                 "k": (60, 60, 60), "y": (255, 230, 120), "o": (255, 160, 60)})
    B["bomb"] = _grid_surface([".kk.", "kggk", "kggk", "kggk", ".gg.", "k..k", "kkkk"],
                              {"k": (34, 34, 34), "g": (90, 96, 84)})
    # Вражеские пули — красно-оранжевые «шарики» с мерцанием
    for name, rr, core, edge in (("e_small", 2, (255, 250, 210), (230, 70, 40)),
                                 ("e_mid", 3, (255, 250, 200), (240, 110, 30)),
                                 ("e_big", 4, (255, 255, 220), (220, 40, 90))):
        frames = []
        for f in range(2):
            S = rr * 2 + 3
            s = pygame.Surface((S, S), pygame.SRCALPHA)
            c = S / 2
            for y in range(S):
                for x in range(S):
                    d = math.hypot(x + 0.5 - c, y + 0.5 - c)
                    if d <= rr + 0.6:
                        col = core if d < rr * (0.45 if f == 0 else 0.6) else edge
                        if d > rr:
                            col = shade(edge, 0.7)
                        s.set_at((x, y), (*col, 255))
            frames.append(s)
        B[name] = frames
    B["e_shell"] = [_grid_surface([".o.", "oyo", "oyo", ".o."],
                                  {"o": (230, 120, 40), "y": (255, 240, 170)})] * 2
    B["e_needle"] = [_grid_surface(["r", "y", "y", "r"],
                                   {"r": (240, 80, 60), "y": (255, 230, 150)})] * 2
    B["muzzle"] = _grid_surface(["..y..", ".yWy.", "yWWWy", ".yWy.", "..y.."],
                                {"y": (255, 210, 90, 220), "W": (255, 255, 230)})
    return B


PICKUP_PAL = {
    "k": (24, 24, 24), "w": (255, 255, 255), "y": (250, 214, 70), "Y": (200, 150, 30),
    "s": (220, 224, 230), "S": (150, 156, 170), "r": (210, 50, 40), "R": (140, 30, 28),
    "g": (90, 190, 80), "G": (40, 120, 50), "b": (80, 140, 230), "B": (40, 70, 160),
    "o": (240, 140, 40), "d": (90, 90, 90), "n": (150, 104, 60), "N": (100, 68, 40),
}

PICKUPS = {
    "coin": [
        "...kkkk...",
        "..kyyyyk..",
        ".kyywwyYk.",
        "kyywyyyyYk",
        "kyywyYYyYk",
        "kyyyyYYyYk",
        "kyyyyyyyYk",
        ".kyyyyyYk.",
        "..kYYYYk..",
        "...kkkk...",
    ],
    "silver": [
        "...kkkk...",
        "..kssssk..",
        ".ksswwsSk.",
        "ksswsssSSk",
        "ksswsSSsSk",
        "kssssSSsSk",
        "ksssssssSk",
        ".ksssssSk.",
        "..kSSSSk..",
        "...kkkk...",
    ],
    "power": [
        "..kkkkkk..",
        ".krrrrrrk.",
        "krwwwwrrRk",
        "krwrrrwrRk",
        "krwrrrwrRk",
        "krwwwwrrRk",
        "krwrrrrrRk",
        "krwrrrrrRk",
        ".kRRRRRRk.",
        "..kkkkkk..",
    ],
    "repair": [
        "..kkkkkk..",
        ".kggggggk.",
        "kggwwwwggk",
        "kgggwwgggk",
        "kgwwwwwwGk",
        "kgwwwwwwGk",
        "kgggwwgGGk",
        "kgggwwgGGk",
        ".kGGGGGGk.",
        "..kkkkkk..",
    ],
    "strike": [
        "..kkkkkk..",
        ".kbbbbbbk.",
        "kbbbwwbbBk",
        "kbbwddwbBk",
        "kbbwddwbBk",
        "kbbwddwbBk",
        "kbbbwwbbBk",
        "kbbwbbwbBk",
        ".kBBBBBBk.",
        "..kkkkkk..",
    ],
    "crate": [
        "kkkkkkkkkk",
        "knnnnnnnNk",
        "knyyyyyyNk",
        "kNNNNNNNNk",
        "knnnyynnNk",
        "knnnyynnNk",
        "knnnnnnnNk",
        "knnnnnnnNk",
        "kNNNNNNNNk",
        "kkkkkkkkkk",
    ],
    "medal": [
        "..kk..kk..",
        "..krkkbk..",
        "...krbk...",
        "...kkkk...",
        "..kyyyyk..",
        ".kyywyyYk.",
        ".kywwwyYk.",
        ".kyywyyYk.",
        "..kYYYYk..",
        "...kkkk...",
    ],
}


def pickup_frames(kind):
    base = _grid_surface(PICKUPS[kind], PICKUP_PAL)
    frames = []
    w, h = base.get_size()
    for i in range(8):
        k = abs(math.cos(i / 8 * math.pi))
        if kind in ("power", "repair", "strike", "crate"):
            k = 1.0
        ww = max(2, int(round(w * (0.25 + 0.75 * k))))
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        sc = pygame.transform.scale(base, (ww, h))
        s.blit(sc, ((w - ww) // 2, 0))
        if kind in ("power", "repair", "strike") and i in (0, 1):
            s.fill((60, 60, 60, 0), special_flags=pygame.BLEND_RGBA_ADD)
        frames.append(s)
    return frames


def cloud(w=90, h=54, seed=0):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w / 2, h / 2
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for y in range(h):
        for x in range(w):
            dx = (x - cx) / (w / 2)
            dy = (y - cy) / (h / 2)
            d = dx * dx + dy * dy
            n = fbm(x * 0.07, y * 0.07, seed, 3)
            v = n * 1.3 - d * 0.9
            if v <= 0.18:
                continue
            light = fbm(x * 0.07 - 0.25, y * 0.07 - 0.25, seed, 3) - n
            th = bayer[y % 4][x % 4] / 16
            if v < 0.26:
                a = 90 if th < 0.5 else 0
            elif v < 0.34:
                a = 170
            else:
                a = 225
            if a == 0:
                continue
            col = (236, 240, 246)
            if light + th * 0.08 > 0.04:
                col = (255, 255, 255)
            elif light < -0.05:
                col = (196, 204, 218)
            s.set_at((x, y), (*col, a))
    return s


def cloud_shadow(c):
    s = c.copy()
    s.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
    s.fill((255, 255, 255, 50), special_flags=pygame.BLEND_RGBA_MULT)
    return s
