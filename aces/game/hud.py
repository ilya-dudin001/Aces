"""Боковые панели HUD: приборная доска истребителя.

Дизайн-система (см. docs/VISUAL_STYLE_GUIDE.md):
  * оливковые листы металла с фаской и латунными заклёпками — корпус;
  * утопленные тёмные «стёкла» — места, где выводятся живые данные;
  * латунные вкладки — заголовки разделов;
  * лампы — дискретные величины, шкалы — непрерывные;
  * янтарный — важное (счёт, цель), белый — значения, серый — подписи.
"""
import math
import pygame

from .. import ui, font, assets, data
from ..config import W, H, FIELD_X, FIELD_R
from ..icons_proxy import get as icon
from ..util import shade
from .world import data_weather

LW = FIELD_X           # ширина левой панели
RW_ = W - FIELD_R      # ширина правой панели
AMBER = (255, 196, 72)


def _side(w, h, mirror=False):
    """Фон боковой панели: лист металла, вертикальный стрингер у кромки поля."""
    s = pygame.Surface((w, h))
    ui.panel(s, (0, 0, w, h), "olive", rivets=False)
    # кромка у игрового поля — тёмный стрингер с заклёпками
    ex = w - 5 if not mirror else 0
    s.fill(ui.OUTLINE, (ex, 0, 5, h))
    s.fill(shade(ui.OLIVE, 0.6), (ex + 1, 0, 3, h))
    s.fill(shade(ui.OLIVE, 0.85), (ex + 1, 0, 1, h))
    for y in range(8, h, 22):
        ui.rivet(s, ex + 1, y)
    return s


class HUD:
    def __init__(self, world, mission):
        self.w = world
        self.m = mission
        lo = world.lo
        self.left = _side(LW, H)
        self.right = _side(RW_, H, mirror=True)
        L = self.left
        Rt = self.right
        # ---- статическая разметка левой панели ----
        ui.panel(L, (6, 6, LW - 17, 98), "dark")
        ui.tab(L, 10, 10, "САМОЛЁТ")
        ui.glass(L, (11, 23, LW - 27, 66), (16, 30, 26), grid=True)
        ui.panel(L, (6, 108, LW - 17, 106), "dark")
        ui.tab(L, 10, 112, "СИСТЕМЫ")
        ui.panel(L, (6, 218, LW - 17, 96), "dark")
        ui.tab(L, 10, 222, "ВООРУЖЕНИЕ")
        ui.panel(L, (6, 318, LW - 17, 36), "dark", rivets=False)
        # ---- правой ----
        ui.panel(Rt, (11, 6, RW_ - 17, 112), "dark")
        ui.tab(Rt, 15, 10, "СЧЁТ")
        ui.glass(Rt, (16, 23, RW_ - 27, 22), (20, 16, 10))
        ui.panel(Rt, (11, 122, RW_ - 17, 172), "dark")
        ui.tab(Rt, 15, 126, f"МИССИЯ {mission['id']}")
        ui.panel(Rt, (11, 298, RW_ - 17, 56), "dark")
        ui.tab(Rt, 15, 302, "МАРШРУТ")
        # портрет — самолёт, перерисованный с удвоенной детализацией
        self.lod = assets.plane_lod(lo.id, lo.skin, 2)

    # ------------------------------------------------------------------
    def draw(self, s):
        w = self.w
        p = w.player
        lo = w.lo
        t = w.t
        s.blit(self.left, (0, 0))
        s.blit(self.right, (FIELD_R, 0))
        X0, X1 = 14, LW - 16
        # ---------------- портрет ----------------
        img = self.lod.get(0, int(t * 30))
        cx, cy = (11 + LW - 16) // 2, 23 + 33
        bob = int(round(math.sin(t * 1.7) * 1.5))
        clip = s.get_clip()
        s.set_clip(pygame.Rect(12, 24, LW - 29, 64))
        s.blit(self.lod.shadow, (cx - img.get_width() // 2 + 8, cy - img.get_height() // 2 + 10))
        s.blit(img, (cx - img.get_width() // 2, cy - img.get_height() // 2 + bob))
        # развёртка «радара» поверх портрета
        sy = 24 + int((t * 30) % 64)
        s.fill((60, 120, 90), (12, sy, LW - 29, 1))
        s.set_clip(clip)
        name = lo.plane["short"]
        font.FONT.draw(s, name, X1, 92, AMBER, align="right")
        frac = p.hp / lo.max_hp
        # ---------------- системы ----------------
        y = 126
        font.FONT.draw(s, "БРОНЯ", X0, y, ui.GREY)
        col = ui.GREEN if frac > 0.5 else (ui.ORANGE if frac > 0.25 else ui.RED)
        if frac <= 0.25 and int(t * 6) % 2:
            col = (255, 240, 220)
        font.FONT.draw(s, f"{int(max(0, p.hp))}/{int(lo.max_hp)}", X1, y, ui.WHITE, align="right")
        ui.bar(s, X0, y + 10, X1 - X0, 8, frac, col, segments=10)
        y += 24
        font.FONT.draw(s, "УСИЛЕНИЕ", X0, y, ui.GREY)
        for i in range(lo.power_max):
            ui.lamp(s, X1 - (lo.power_max - i) * 9 + 1, y - 1, i < p.power, ui.RED, 8)
        y += 14
        font.FONT.draw(s, "ФОРСАЖ", X0, y, ui.GREY)
        font.FONT.draw(s, "SHIFT", X1, y, ui.DGREY, align="right")
        ui.bar(s, X0, y + 10, X1 - X0, 4, p.wep / lo.wep_cap, (120, 180, 255) if not p.wep_on else (235, 245, 255))
        y += 19
        font.FONT.draw(s, "БОЧКА", X0, y, ui.GREY)
        font.FONT.draw(s, "C", X1, y, ui.DGREY, align="right")
        rc = 1 - p.roll_cd / lo.roll_cd if lo.roll_cd else 1
        ui.bar(s, X0, y + 10, X1 - X0, 4, rc, ui.GREEN if rc >= 1 else (90, 120, 80))
        y += 19
        if lo.shield:
            font.FONT.draw(s, "ЩИТ", X0, y, ui.GREY)
            for i in range(lo.shield):
                ui.lamp(s, X1 - (lo.shield - i) * 9 + 1, y - 1, i < p.shield, ui.BLUE, 8)
            y += 13
        font.FONT.draw(s, data.SPECIAL_NAMES[lo.special].upper(), X0, y, ui.GREY)
        for i in range(5):
            ui.lamp(s, X1 - (5 - i) * 7 + 1, y, i < lo.special_lv, ui.ORANGE, 6)
        # ---------------- вооружение ----------------
        y = 236
        font.FONT.draw(s, "АВИАУДАР", X0, y, ui.GREY)
        font.FONT.draw(s, "X", X1, y, ui.DGREY, align="right")
        y += 9
        for i in range(max(p.strikes, 0)):
            s.blit(icon("strike"), (X0 - 2 + i * 15, y))
        if p.strikes == 0:
            font.FONT.draw(s, "НЕТ", X0, y + 5, ui.DGREY)
        y += 20
        if lo.heavy:
            from .. import parts_data
            hp = parts_data.PART_BY_ID[lo.equip["heavy"]]
            font.FONT.draw(s, hp["name"].upper()[:22], X0, y, ui.ORANGE)
        for i, ln in enumerate(("WASD/СТРЕЛКИ — ПОЛЁТ", "X — АВИАУДАР  C — БОЧКА")):
            font.FONT.draw(s, ln, (LW - 5) // 2, 290 + i * 10, ui.DGREY, shadow=None, align="center")
        # оснащение — утопленные гнёзда
        from .. import parts_data
        yy = 323
        for i, cat in enumerate(parts_data.CATEGORIES):
            pid = lo.equip.get(cat["id"])
            x = 10 + (i % 9) * 17
            ui.glass(s, (x, yy, 17, 17), (24, 28, 30))
            if pid:
                part = parts_data.PART_BY_ID[pid]
                s.blit(icon(part["icon"]), (x + 1, yy + 1))
                s.fill(parts_data.RARITY[part["rarity"]]["col"], (x + 2, yy + 15, 13, 1))
        font.FONT.draw(s, "ESC — ПАУЗА", (LW - 5) // 2, 344, ui.DGREY, shadow=None, align="center")

        # ---------------- правая панель ----------------
        R = FIELD_R + 18
        RR = W - 16
        sc = f"{w.score:08d}"
        # табло: незначащие нули приглушены
        nz = len(sc) - len(sc.lstrip("0")) if w.score else 7
        x = R
        lead = sc[:nz]
        if lead:
            x += font.BIG.draw(s, lead, x, 27, (90, 66, 30), shadow=None) + 2
        font.BIG.draw(s, sc[nz:], x, 27, AMBER, shadow=(70, 40, 10))
        font.FONT.draw(s, "МОНЕТЫ", R, 52, ui.GREY)
        ui.coins(s, RR - 4, 52, int(w.coins), align="right")
        font.FONT.draw(s, "СБИТО", R, 64, ui.GREY)
        font.FONT.draw(s, str(w.kills), RR, 64, ui.WHITE, align="right")
        font.FONT.draw(s, "КОМБО", R, 76, ui.GREY)
        mult = 1 + min(w.combo, 30) // 6
        if w.combo > 1:
            col = AMBER if mult > 1 else ui.WHITE
            font.FONT.draw(s, f"{w.combo}", RR - 26, 76, col, align="right")
            # значок множителя
            bx = RR - 22
            s.fill(ui.OUTLINE, (bx, 74, 22, 11))
            s.fill(shade(col, 0.55), (bx + 1, 75, 20, 9))
            font.FONT.draw(s, f"×{mult}", bx + 11, 76, (255, 250, 230), shadow=None, align="center")
            ui.bar(s, R, 90, RR - R, 3, w.combo_t / 1.6, AMBER)
        if w.crates:
            s.blit(icon("crate"), (R - 2, 97))
            font.FONT.draw(s, f"× {w.crates}", R + 18, 101, AMBER)
        font.FONT.draw(s, w.diff["name"].upper(), RR, 101, ui.DGREY, align="right")
        # миссия
        lines = font.FONT.wrap(self.m["name"].upper(), RR - R)
        y = 140
        for ln in lines[:2]:
            font.FONT.draw(s, ln, R, y, ui.WHITE)
            y += 10
        y += 4
        s.fill(shade(ui.OLIVE, 0.6), (R, y, RR - R, 1))
        y += 5
        for text, frac in w.objective.hud():
            if text:
                font.FONT.draw(s, text, R, y, AMBER if text.startswith("ЦЕЛЬ") else ui.WHITE)
                y += 10
            if frac is not None:
                ui.bar(s, R, y, RR - R, 4, frac, ui.GREEN if frac >= 0.999 else ui.ORANGE)
                y += 8
            if y > 268:
                break
        wt = data_weather(self.m).upper()
        if font.FONT.size(wt)[0] > RR - R + 4:
            wt = wt.split(",")[0]
        font.FONT.draw(s, wt, (FIELD_R + W) // 2, 280, ui.GREY, align="center")
        # маршрут: дорожка с отметками и силуэтом-маркером
        prog = min(1.0, max(0.0, (w.t - 1.5) / w.duration))
        if w.state in ("warn", "boss", "clear", "wrap"):
            prog = 1.0
        font.FONT.draw(s, f"{int(prog * 100)}%", RR, 304, ui.GREY, align="right")
        ty = 326
        ui.glass(s, (R - 2, ty - 4, RR - R + 4, 10), (22, 26, 24))
        for k in range(11):
            tx = R + int((RR - R - 1) * k / 10)
            s.fill((70, 90, 70) if k / 10 > prog else (120, 200, 110), (tx, ty - 2, 1, 1 if k % 5 else 4))
        px = R + int((RR - R - 1) * prog)
        s.fill((120, 200, 110), (R, ty + 2, px - R, 1))
        pygame.draw.polygon(s, AMBER, [(px, ty - 2), (px - 3, ty + 4), (px + 3, ty + 4)])
        s.fill(ui.OUTLINE, (px - 3, ty + 5, 7, 1))
        if self.m.get("boss"):
            bx = RR - 2
            ui.lamp(s, bx - 3, ty - 3, w.state in ("warn", "boss") and int(t * 4) % 2, ui.RED, 7)
            font.FONT.draw(s, "БОСС", bx + 1, 340, ui.RED if w.state in ("warn", "boss") else ui.DGREY,
                           align="right")
        if w.lo.supply:
            font.FONT.draw(s, f"СНАБЖЕНИЕ {int(w.supply_t)}", R, 340, (140, 220, 140))
