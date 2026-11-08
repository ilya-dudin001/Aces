"""Боковые панели HUD в стиле приборной доски."""
import math
import pygame

from .. import ui, font, assets, data
from ..config import W, H, FIELD_X, FIELD_R
from ..icons_proxy import get as icon
from ..util import fmt_money, shade


def _plate(w, h, seed=0):
    s = pygame.Surface((w, h))
    base = (54, 60, 50)
    s.fill(base)
    for y in range(0, h, 2):
        s.fill(shade(base, 0.96 if (y // 2) % 2 else 1.0), (0, y, w, 1))
    for y in range(40, h, 90):
        s.fill(shade(base, 0.7), (0, y, w, 1))
        s.fill(shade(base, 1.2), (0, y + 1, w, 1))
        for x in range(6, w, 12):
            s.fill(shade(base, 0.5), (x, y + 4, 2, 2))
            s.fill(shade(base, 1.4), (x, y + 4, 1, 1))
    return s


class HUD:
    def __init__(self, world, mission):
        self.w = world
        self.m = mission
        self.left = _plate(FIELD_X, H, 1)
        self.right = _plate(W - FIELD_R, H, 2)
        p = world.player
        big = p.sprite.get(0, 0)
        self.portrait = pygame.transform.scale(big, (big.get_width() * 2, big.get_height() * 2))
        # статичная разметка
        for surf in (self.left, self.right):
            ui.panel(surf, (6, 6, surf.get_width() - 12, H - 12), "olive")
        ui.panel(self.left, (12, 12, FIELD_X - 24, 86), "dark")
        ui.panel(self.right, (12, 12, W - FIELD_R - 24, 112), "dark")
        ui.panel(self.right, (12, 130, W - FIELD_R - 24, 150), "dark")

    def draw(self, s):
        w = self.w
        p = w.player
        lo = w.lo
        s.blit(self.left, (0, 0))
        s.blit(self.right, (FIELD_R, 0))
        L = 16
        # ---- левая панель ----
        s.blit(self.portrait, (FIELD_X // 2 - self.portrait.get_width() // 2, 20))
        font.FONT.draw(s, lo.plane["short"], FIELD_X // 2, 86, ui.YELLOW, align="center")
        y = 108
        font.FONT.draw(s, "БРОНЯ", L, y, ui.GREY)
        frac = p.hp / lo.max_hp
        col = ui.GREEN if frac > 0.5 else (ui.ORANGE if frac > 0.25 else ui.RED)
        if frac <= 0.25 and int(w.t * 6) % 2:
            col = (255, 255, 255)
        font.FONT.draw(s, f"{int(max(0, p.hp))}/{int(lo.max_hp)}", FIELD_X - 16, y, ui.WHITE, align="right")
        ui.bar(s, L, y + 10, FIELD_X - 32, 7, frac, col, segments=10)
        y += 28
        font.FONT.draw(s, "УСИЛЕНИЕ", L, y, ui.GREY)
        ui.pips(s, FIELD_X - 16 - 2 * 9 - 6, y, p.power, 2, ui.RED, size=7)
        y += 16
        font.FONT.draw(s, "АВИАУДАР [X]", L, y, ui.GREY)
        y += 10
        for i in range(max(p.strikes, 0)):
            s.blit(icon("strike"), (L - 2 + i * 15, y))
        if p.strikes == 0:
            font.FONT.draw(s, "НЕТ", L, y + 5, ui.DGREY)
        y += 22
        if lo.has("wep"):
            font.FONT.draw(s, "ФОРСАЖ [SHIFT]", L, y, ui.GREY)
            ui.bar(s, L, y + 10, FIELD_X - 32, 5, p.wep, (120, 180, 255) if not p.wep_on else (255, 255, 255))
            y += 22
        font.FONT.draw(s, data.SPECIAL_NAMES[lo.special].upper(), L, y, ui.GREY)
        ui.pips(s, L, y + 10, lo.special_lv, 5, ui.ORANGE, size=5)
        y += 24
        font.FONT.draw(s, "МОДУЛИ", L, y, ui.GREY)
        y += 10
        mods = list(lo.mods)
        for i, mid in enumerate(mods):
            s.blit(icon(data.MODULE_BY_ID[mid]["icon"]), (L - 2 + (i % 8) * 18, y + (i // 8) * 18))
        if not mods:
            font.FONT.draw(s, "—", L, y + 4, ui.DGREY)
        # подсказка управления
        hy = H - 52
        for line in ("СТРЕЛКИ/WASD - ПОЛЁТ", "X - АВИАУДАР", "ESC - ПАУЗА"):
            font.FONT.draw(s, line, FIELD_X // 2, hy, ui.DGREY, shadow=None, align="center")
            hy += 10
        # ---- правая панель ----
        R = FIELD_R + 16
        RW = W - FIELD_R - 32
        font.FONT.draw(s, "СЧЁТ", R, 20, ui.GREY)
        font.BIG.draw(s, f"{w.score:08d}", R, 30, ui.WHITE)
        font.FONT.draw(s, "МОНЕТЫ", R, 52, ui.GREY)
        ui.coins(s, R + 4, 62, int(w.coins))
        font.FONT.draw(s, "СБИТО", R, 78, ui.GREY)
        font.FONT.draw(s, str(w.kills), R + RW, 78, ui.WHITE, align="right")
        font.FONT.draw(s, "КОМБО", R, 92, ui.GREY)
        mult = 1 + min(w.combo, 30) // 6
        if w.combo > 1:
            col = ui.YELLOW if mult > 1 else ui.WHITE
            font.FONT.draw(s, f"{w.combo} × {mult}", R + RW, 92, col, align="right")
            ui.bar(s, R, 104, RW, 3, w.combo_t / 1.6, ui.YELLOW)
        # миссия и прогресс
        font.FONT.draw(s, f"МИССИЯ {self.m['id']}", R, 138, ui.YELLOW)
        lines = font.FONT.wrap(self.m["name"].upper(), RW)
        for i, ln in enumerate(lines[:2]):
            font.FONT.draw(s, ln, R, 150 + i * 10, ui.WHITE)
        prog = min(1.0, max(0.0, (w.t - 1.5) / w.duration))
        if w.state in ("warn", "boss", "clear"):
            prog = 1.0
        bx, by, bh = R + RW // 2 - 4, 176, 90
        s.fill(ui.BLACK, (bx - 1, by - 1, 10, bh + 2))
        s.fill((30, 34, 30), (bx, by, 8, bh))
        fh = int(bh * prog)
        s.fill((110, 160, 90), (bx, by + bh - fh, 8, fh))
        for k in range(0, bh, 10):
            s.fill(ui.BLACK, (bx - 3, by + k, 3, 1))
        # символ босса на вершине
        s.blit(icon("ace" if w.state in ("boss", "warn") else "star_off"), (bx - 4, by - 20))
        s.blit(icon("wingman"), (bx - 4, by + bh - fh - 8))
        font.FONT.draw(s, f"{int(prog * 100)}%", R + RW, by + bh - 8, ui.GREY, align="right")
        # сложность и звёзды
        font.FONT.draw(s, w.diff["name"].upper(), R + RW // 2, 296, ui.GREY, align="center")
        if w.lo.has("supply"):
            font.FONT.draw(s, f"СНАБЖЕНИЕ {int(w.supply_t)}", R + RW // 2, 310, (140, 220, 140), align="center")
