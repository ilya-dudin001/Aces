"""Спрайты снарядов игрока и бонусов (эффекты — в gfx/vfx.py)."""
import math
import pygame

from ..util import shade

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
