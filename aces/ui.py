"""Элементы интерфейса в стиле военных приборных панелей."""
import math
import pygame

from . import font as F
from . import icons_proxy as icons
from .util import shade, fmt_money

BG = (22, 26, 32)
OLIVE = (66, 72, 54)
OLIVE_D = (44, 48, 36)
STEEL = (70, 76, 84)
PAPER = (206, 194, 160)
YELLOW = (240, 200, 80)
WHITE = (236, 236, 228)
GREY = (150, 152, 150)
DGREY = (96, 98, 96)
RED = (220, 70, 56)
GREEN = (120, 200, 96)
BLUE = (110, 160, 230)
ORANGE = (240, 150, 50)
BLACK = (12, 12, 14)

CAT_COL = {"Атака": RED, "Защита": BLUE, "Тактика": YELLOW, "Экономика": GREEN}


OUTLINE = (16, 18, 26)
GLASS = (14, 20, 22)
AMBER = (255, 196, 72)
BRASS = (196, 150, 66)

STYLES = {"olive": OLIVE, "dark": (34, 38, 44), "steel": STEEL, "paper": PAPER,
          "red": (110, 40, 34), "sel": (92, 98, 66)}

_plate_cache = {}


def _plate(size, base, brushed=True):
    """Лист металла: квантованный вертикальный градиент + тонкая шлифовка."""
    key = (size, base, brushed)
    p = _plate_cache.get(key)
    if p is not None:
        return p
    w, h = size
    p = pygame.Surface((w, h))
    bands = 4
    for i in range(bands):
        y0 = h * i // bands
        y1 = h * (i + 1) // bands
        p.fill(shade(base, 1.07 - 0.05 * i), (0, y0, w, y1 - y0))
    if brushed:
        for y in range(2, h - 1, 3):
            p.fill(shade(base, 0.955), (0, y, w, 1))
    if len(_plate_cache) > 400:
        _plate_cache.clear()
    _plate_cache[key] = p
    return p


def rivet(surf, x, y, base=BRASS):
    surf.fill(shade(base, 0.45), (x, y, 3, 3))
    surf.fill(base, (x, y, 2, 2))
    surf.fill(shade(base, 1.5), (x, y, 1, 1))


def panel(surf, rect, style="olive", rivets=True, alpha=None):
    r = pygame.Rect(rect)
    base = STYLES.get(style, OLIVE)
    if alpha is not None:
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        s.fill((*base, alpha))
        surf.blit(s, r.topleft)
    elif r.width > 2 and r.height > 2:
        surf.blit(_plate(r.size, base, style != "paper"), r.topleft)
    # фаска: внешний тёмный контур, светлая кромка сверху-слева, тень снизу-справа
    surf.fill(OUTLINE, (r.left, r.top, r.width, 1))
    surf.fill(OUTLINE, (r.left, r.bottom - 1, r.width, 1))
    surf.fill(OUTLINE, (r.left, r.top, 1, r.height))
    surf.fill(OUTLINE, (r.right - 1, r.top, 1, r.height))
    surf.fill(shade(base, 1.45), (r.left + 1, r.top + 1, r.width - 2, 1))
    surf.fill(shade(base, 1.22), (r.left + 1, r.top + 2, 1, r.height - 3))
    surf.fill(shade(base, 0.55), (r.left + 1, r.bottom - 2, r.width - 2, 1))
    surf.fill(shade(base, 0.68), (r.right - 2, r.top + 2, 1, r.height - 3))
    if rivets and r.width > 20 and r.height > 16:
        for x, y in ((r.left + 3, r.top + 3), (r.right - 6, r.top + 3), (r.left + 3, r.bottom - 6),
                     (r.right - 6, r.bottom - 6)):
            rivet(surf, x, y, shade(base, 1.25) if style not in ("olive", "steel") else BRASS)


def glass(surf, rect, tint=GLASS, grid=False):
    """Утопленное стекло прибора: внутренняя тень сверху-слева, блик снизу-справа."""
    r = pygame.Rect(rect)
    surf.fill(OUTLINE, r)
    inner = r.inflate(-2, -2)
    surf.fill(tint, inner)
    surf.fill(shade(tint, 0.6), (inner.left, inner.top, inner.width, 1))
    surf.fill(shade(tint, 0.75), (inner.left, inner.top, 1, inner.height))
    surf.fill(shade(base_hi(tint), 1.0), (inner.left + 1, inner.bottom - 1, inner.width - 1, 1))
    if grid:
        gc = shade(tint, 1.6)
        for x in range(inner.left + 8, inner.right, 12):
            for y in range(inner.top + 2, inner.bottom - 1, 2):
                surf.fill(gc, (x, y, 1, 1))
        for y in range(inner.top + 8, inner.bottom, 12):
            for x in range(inner.left + 2, inner.right - 1, 2):
                surf.fill(gc, (x, y, 1, 1))


def base_hi(c):
    return tuple(min(255, v + 34) for v in c)


def tab(surf, x, y, text, col=YELLOW, w=None):
    """Заголовок-вкладка: латунная планка + надпись трафаретом."""
    tw = F.FONT.size(text)[0]
    w = w or tw + 14
    surf.fill(OUTLINE, (x, y, w, 11))
    surf.fill(shade(BRASS, 0.55), (x + 1, y + 1, w - 2, 9))
    surf.fill(shade(BRASS, 0.8), (x + 1, y + 1, w - 2, 1))
    surf.fill(col, (x + 2, y + 2, 2, 7))
    F.FONT.draw(surf, text, x + 7, y + 2, (255, 240, 200), shadow=(40, 26, 10))
    return w


def lamp(surf, x, y, on, col=RED, size=7):
    """Лампа-индикатор с выпуклым стеклом."""
    surf.fill(OUTLINE, (x, y, size, size))
    c = col if on else shade(col, 0.28)
    surf.fill(shade(c, 0.75), (x + 1, y + 1, size - 2, size - 2))
    surf.fill(c, (x + 1, y + 1, size - 3, size - 3))
    if on:
        surf.fill(shade(c, 1.6), (x + 2, y + 2, 1, 1))
        if size >= 7:
            surf.fill(shade(c, 1.3), (x + 3, y + 2, 1, 1))


def button(surf, rect, text, state="normal", icon=None, small=False):
    r = pygame.Rect(rect)
    style = {"normal": "olive", "hover": "sel", "disabled": "dark", "active": "red"}.get(state, "olive")
    panel(surf, r, style, rivets=False)
    if state == "hover":
        # янтарная рамка выбора + маркеры по краям
        surf.fill(AMBER, (r.left, r.top, r.width, 1))
        surf.fill(AMBER, (r.left, r.bottom - 1, r.width, 1))
        surf.fill(AMBER, (r.left, r.top, 2, r.height))
        surf.fill(AMBER, (r.right - 2, r.top, 2, r.height))
        cy = r.centery
        for i in range(3):
            surf.fill(AMBER, (r.left + 4 + i, cy - 2 + i, 1, 5 - 2 * i))
            surf.fill(AMBER, (r.right - 5 - i, cy - 2 + i, 1, 5 - 2 * i))
    col = WHITE if state in ("normal", "active") else (YELLOW if state == "hover" else DGREY)
    fnt = F.FONT
    tx = r.centerx
    if icon:
        ic = icons.get(icon, 1)
        tw = fnt.size(text)[0] + 20
        surf.blit(ic, (r.centerx - tw // 2, r.centery - 8))
        tx = r.centerx - tw // 2 + 20 + fnt.size(text)[0] // 2
    fnt.draw(surf, text, tx, r.centery - 3, col, align="center")


def bar(surf, x, y, w, h, frac, color, segments=0, back=(20, 22, 24)):
    """Шкала: утопленный жёлоб, объёмная заливка, блик по верху, яркий «кончик»."""
    frac = max(0.0, min(1.0, frac))
    surf.fill(OUTLINE, (x - 1, y - 1, w + 2, h + 2))
    surf.fill(back, (x, y, w, h))
    surf.fill(shade(back, 0.6), (x, y, w, 1))
    fw = int(w * frac)
    if fw > 0:
        surf.fill(color, (x, y, fw, h))
        if h >= 3:
            surf.fill(shade(color, 1.35), (x, y, fw, 1))
            surf.fill(shade(color, 0.68), (x, y + h - 1, fw, 1))
        if h >= 6:
            surf.fill(shade(color, 1.15), (x, y + 1, fw, 1))
            surf.fill(shade(color, 0.82), (x, y + h - 2, fw, 1))
        if fw < w:
            surf.fill(shade(color, 1.6), (x + fw - 1, y, 1, h))
    if segments:
        for i in range(1, segments):
            sx = x + int(w * i / segments)
            surf.fill(OUTLINE, (sx, y, 1, h))
            if sx - 1 < x + fw:
                surf.fill(shade(color, 1.2), (sx - 1, y, 1, 1))


def pips(surf, x, y, level, maxl, col=YELLOW, size=5):
    for i in range(maxl):
        lamp(surf, x + i * (size + 2) - 1, y - 1, i < level, col, size + 2)


def coins(surf, x, y, amount, col=YELLOW, align="left"):
    txt = fmt_money(amount)
    w = F.FONT.size(txt)[0] + 14
    if align == "right":
        x -= w
    surf.blit(icons.get("coin", 1), (x - 3, y - 5))
    F.FONT.draw(surf, txt, x + 12, y, col)
    return w


def title_bar(surf, text, y=8, sub=None):
    panel(surf, (0, y - 4, surf.get_width(), 22), "dark", rivets=False)
    F.BIG.draw(surf, text, 14, y, YELLOW)
    if sub:
        F.FONT.draw(surf, sub, surf.get_width() - 14, y + 4, GREY, align="right")


def stencil_box(surf, rect, title, col=YELLOW):
    r = pygame.Rect(rect)
    panel(surf, r, "dark")
    tab(surf, r.left + 5, r.top + 5, title, col)


def blink(t, period=0.8):
    return (t % period) < period * 0.6


class Hit:
    """Простая система кликабельных областей для мыши."""

    def __init__(self):
        self.zones = []

    def clear(self):
        self.zones = []

    def add(self, rect, key):
        self.zones.append((pygame.Rect(rect), key))

    def at(self, pos):
        if pos is None:
            return None
        for r, k in reversed(self.zones):
            if r.collidepoint(pos):
                return k
        return None
