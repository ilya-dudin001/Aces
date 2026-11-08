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


def panel(surf, rect, style="olive", rivets=True, alpha=None):
    r = pygame.Rect(rect)
    base = {"olive": OLIVE, "dark": (34, 38, 44), "steel": STEEL, "paper": PAPER,
            "red": (110, 40, 34), "sel": (92, 98, 66)}.get(style, OLIVE)
    if alpha is not None:
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        s.fill((*base, alpha))
        surf.blit(s, r.topleft)
    else:
        surf.fill(base, r)
        # лёгкая текстура «листа металла»
        if style != "paper":
            for y in range(r.top + 3, r.bottom - 2, 6):
                surf.fill(shade(base, 0.95), (r.left + 2, y, r.width - 4, 1))
    surf.fill(BLACK, (r.left, r.top, r.width, 1))
    surf.fill(BLACK, (r.left, r.bottom - 1, r.width, 1))
    surf.fill(BLACK, (r.left, r.top, 1, r.height))
    surf.fill(BLACK, (r.right - 1, r.top, 1, r.height))
    surf.fill(shade(base, 1.35), (r.left + 1, r.top + 1, r.width - 2, 1))
    surf.fill(shade(base, 1.2), (r.left + 1, r.top + 1, 1, r.height - 2))
    surf.fill(shade(base, 0.6), (r.left + 1, r.bottom - 2, r.width - 2, 1))
    surf.fill(shade(base, 0.7), (r.right - 2, r.top + 1, 1, r.height - 2))
    if rivets and r.width > 20 and r.height > 16:
        for x, y in ((r.left + 4, r.top + 4), (r.right - 5, r.top + 4), (r.left + 4, r.bottom - 5),
                     (r.right - 5, r.bottom - 5)):
            surf.fill(shade(base, 0.55), (x, y, 2, 2))
            surf.fill(shade(base, 1.5), (x, y, 1, 1))


def button(surf, rect, text, state="normal", icon=None, small=False):
    r = pygame.Rect(rect)
    style = {"normal": "olive", "hover": "sel", "disabled": "dark", "active": "red"}.get(state, "olive")
    panel(surf, r, style, rivets=False)
    if state == "hover":
        surf.fill(YELLOW, (r.left, r.top, 2, r.height))
        surf.fill(YELLOW, (r.right - 2, r.top, 2, r.height))
    col = WHITE if state in ("normal", "active") else (YELLOW if state == "hover" else DGREY)
    fnt = F.FONT if small or r.height < 20 else F.FONT
    tx = r.centerx
    if icon:
        ic = icons.get(icon, 1)
        tw = fnt.size(text)[0] + 20
        surf.blit(ic, (r.centerx - tw // 2, r.centery - 8))
        tx = r.centerx - tw // 2 + 20 + fnt.size(text)[0] // 2
    fnt.draw(surf, text, tx, r.centery - 3, col, align="center")


def bar(surf, x, y, w, h, frac, color, segments=0, back=(20, 22, 24)):
    frac = max(0.0, min(1.0, frac))
    surf.fill(BLACK, (x - 1, y - 1, w + 2, h + 2))
    surf.fill(back, (x, y, w, h))
    fw = int(w * frac)
    if fw > 0:
        surf.fill(color, (x, y, fw, h))
        surf.fill(shade(color, 1.3), (x, y, fw, 1))
        surf.fill(shade(color, 0.7), (x, y + h - 1, fw, 1))
    if segments:
        for i in range(1, segments):
            sx = x + int(w * i / segments)
            surf.fill(BLACK, (sx, y, 1, h))


def pips(surf, x, y, level, maxl, col=YELLOW, size=5):
    for i in range(maxl):
        r = (x + i * (size + 2), y, size, size)
        surf.fill(BLACK, (r[0] - 1, r[1] - 1, size + 2, size + 2))
        surf.fill(col if i < level else (40, 42, 44), r)
        if i < level:
            surf.fill(shade(col, 1.4), (r[0], r[1], size, 1))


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
    surf.fill(col, (r.left + 6, r.top + 6, 3, 9))
    F.FONT.draw(surf, title, r.left + 13, r.top + 7, col)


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
