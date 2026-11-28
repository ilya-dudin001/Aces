"""HUD боя: боковые приборные панели в стиле кабины истребителя.

Левая панель — состояние самолёта (броня, форсаж, бочка, вооружение, оснащение).
Правая — счёт, серия, задание и маршрут. Статичная часть (металл, шкалы,
подписи, иконки) рисуется один раз при создании; каждый кадр — только стрелки,
лампы, барабаны и текст задания.
"""
import math
import random
import pygame

from .. import ui, font, data, parts_data
from ..config import W, H, FIELD_X, FIELD_R
from ..icons_proxy import get as icon
from ..util import shade
from .world import data_weather

LW = FIELD_X           # ширина левой панели
RW = W - FIELD_R       # ширина правой панели

METAL = (46, 50, 44)
BRASS = (150, 120, 60)
BRASS_D = (90, 70, 36)
FACE = (14, 14, 16)
TICK = (220, 220, 210)
NEEDLE = (250, 240, 200)
LABEL = (200, 190, 160)
LABEL_D = (140, 134, 110)
DIGIT = (236, 236, 228)
INK = (52, 44, 34)
INK2 = (110, 96, 74)
INK_RED = (170, 50, 40)
TAG_BAR = (150, 136, 100)
TAG_OK = (80, 110, 60)
LAMP_AMBER = (255, 180, 60)
LAMP_RED = (255, 70, 50)
LAMP_GREEN = (120, 230, 100)
LAMP_ORANGE = (240, 150, 50)
LAMP_BLUE = (110, 170, 255)

A0, A1 = math.radians(225), math.radians(-45)   # шкала приборов: 270° по часовой


def _metal(w, h, seed):
    s = pygame.Surface((w, h))
    s.fill(METAL)
    rnd = random.Random(seed)
    for _ in range(w * h // 18):
        s.set_at((rnd.randrange(w), rnd.randrange(h)), shade(METAL, rnd.choice((0.9, 1.08))))
    return s


def _screw(s, x, y):
    pygame.draw.circle(s, (30, 30, 30), (x, y), 3)
    pygame.draw.circle(s, (120, 124, 116), (x, y), 2)
    s.fill((40, 40, 40), (x - 1, y, 3, 1))


def _lamp(s, x, y, on, col, r=4):
    pygame.draw.circle(s, (20, 20, 20), (x, y), r + 1)
    pygame.draw.circle(s, col if on else shade(col, 0.25), (x, y), r)
    if on and r >= 3:
        s.fill(shade(col, 1.6), (x - 1, y - r // 2, 2, 1))


class Gauge:
    """Круглый стрелочный прибор: лицевая часть статична, стрелка плавно догоняет значение."""

    def __init__(self, cx, cy, r, label, red_low=False, small=False):
        self.cx, self.cy, self.r = cx, cy, r
        self.label = label
        self.red_low = red_low
        self.small = small
        self.shown = None

    def draw_face(self, s):
        cx, cy, r = self.cx, self.cy, self.r
        pygame.draw.circle(s, BRASS, (cx, cy), r + 3)
        pygame.draw.circle(s, BRASS_D, (cx, cy), r + 3, 1)
        pygame.draw.circle(s, FACE, (cx, cy), r)
        if self.red_low:
            for i in range(26):
                a = A0 + (A1 - A0) * i / 100
                pygame.draw.line(s, (200, 50, 40), self._pt(a, r - 3), self._pt(a, r - 6), 2)
        big = r > 40
        for i in range(11):
            a = A0 + (A1 - A0) * i / 10
            ln = (6 if big else 4) if i % 5 == 0 else (3 if big else 2)
            pygame.draw.line(s, TICK, self._pt(a, r - 2), self._pt(a, r - 2 - ln), 1)
        font.FONT.draw(s, self.label, cx, cy + r - (9 if self.small else 16), LABEL, align="center")

    def _pt(self, a, rad):
        return self.cx + math.cos(a) * rad, self.cy - math.sin(a) * rad

    def draw(self, s, ox, frac, dt, value=None, col=DIGIT):
        frac = max(0.0, min(1.0, frac))
        if self.shown is None:
            self.shown = frac
        self.shown += (frac - self.shown) * min(1.0, dt * 9)
        a = A0 + (A1 - A0) * self.shown
        cx = self.cx + ox
        if value is not None:
            f = font.FONT if self.small else font.BIG
            f.draw(s, value, cx, self.cy - self.r // 2 - (1 if self.small else 4), col, align="center")
        tip = (cx + math.cos(a) * (self.r - 6), self.cy - math.sin(a) * (self.r - 6))
        pygame.draw.line(s, NEEDLE, (cx, self.cy), tip, 2)
        pygame.draw.circle(s, (120, 100, 60), (cx, self.cy), 3 if self.r > 40 else 2)


class Drum:
    """Барабанный счётчик из окошек с цифрами."""

    def __init__(self, x, y, digits, big=True, col=DIGIT, cw=None):
        self.x, self.y, self.digits, self.big, self.col = x, y, digits, big, col
        self.cw = cw or (12 if big else 8)
        self.ch = 16 if big else 12

    @property
    def width(self):
        return self.digits * (self.cw + 1) - 1

    def draw_frame(self, s):
        wd = self.width + 4
        s.fill(BRASS, (self.x - 2, self.y - 2, wd, 1))
        s.fill(BRASS, (self.x - 2, self.y + self.ch + 1, wd, 1))
        for i in range(self.digits):
            x = self.x + i * (self.cw + 1)
            s.fill((10, 10, 12), (x, self.y, self.cw, self.ch))
            s.fill((30, 30, 34), (x, self.y + self.ch // 2, self.cw, 1))

    def draw(self, s, ox, value):
        txt = str(max(0, int(value))).rjust(self.digits, "0")[-self.digits:]
        f = font.BIG if self.big else font.FONT
        for i, ch in enumerate(txt):
            x = ox + self.x + i * (self.cw + 1) + self.cw // 2 + (1 if self.big else 0)
            f.draw(s, ch, x, self.y + (1 if self.big else 3), self.col, align="center")


class HUD:
    def __init__(self, world, mission):
        self.w = world
        self.m = mission
        self.lo = world.lo
        self.last_t = world.t
        self._wrap_cache = {}
        self._build_left()
        self._build_right()

    # ---------------- статика ----------------
    def _panel(self, w, seed):
        s = _metal(w, H, seed)
        for x, y in ((5, 5), (w - 6, 5), (5, H - 6), (w - 6, H - 6)):
            _screw(s, x, y)
        return s

    def _build_left(self):
        lo = self.lo
        s = self.left = self._panel(LW, 3)
        s.fill((8, 8, 8), (LW - 2, 0, 2, H))
        cx = LW // 2
        r = min(56, LW // 2 - 11)
        self.g_armor = Gauge(cx, 12 + r, r, "БРОНЯ", red_low=True)
        self.g_armor.draw_face(s)
        font.FONT.draw(s, f"ИЗ {int(lo.max_hp)}", cx, self.g_armor.cy + 18, LABEL_D, align="center")
        r2 = min(28, (LW - 30) // 4)
        cy2 = self.g_armor.cy + r + r2 + 14
        gx = r2 + 8
        self.g_wep = Gauge(cx - gx, cy2, r2, "ФОРСАЖ", small=True)
        self.g_roll = Gauge(cx + gx, cy2, r2, "БОЧКА", small=True)
        for g, key in ((self.g_wep, "SHIFT"), (self.g_roll, "C")):
            g.draw_face(s)
            font.FONT.draw(s, key, g.cx, cy2 + r2 + 5, LABEL_D, align="center")
        # блок ламп
        self.rows = [("strike", "АВИАУДАР  X"), ("power", "УСИЛЕНИЕ")]
        self.rows.append(("special", data.SPECIAL_NAMES[lo.special].upper().replace("КУРСОВАЯ", "КУРС.")))
        if lo.shield:
            self.rows.append(("shield", "ЩИТ"))
        self.heavy_name = None
        if lo.heavy:
            name = parts_data.PART_BY_ID[lo.equip["heavy"]]["name"].upper()
            while font.FONT.size(name)[0] > LW - 40 and " " in name:
                name = name.rsplit(" ", 1)[0]
            self.heavy_name = name
            self.rows.append(("heavy", name))
        self.rows.append(("damage", "ПОВРЕЖДЕНИЕ"))
        bx, by = 8, cy2 + r2 + 16
        bw, bh = LW - 16, H - 32 - (cy2 + r2 + 16)
        self.block = (bx, by, bw, bh)
        s.fill((26, 28, 24), (bx, by, bw, bh))
        pygame.draw.rect(s, (90, 90, 80), (bx, by, bw, bh), 1)
        cell = (bw - 8) // 9
        content = 7 + len(self.rows) * 13 + 2 + 10 + cell + 4
        extra = max(0, bh - content)
        step = 13 + extra / (len(self.rows) + 2)
        y = by + 7 + extra / (len(self.rows) + 2)
        self.row_y = []
        for key, label in self.rows:
            font.FONT.draw(s, label, bx + 5, int(y), ORANGE_TEXT if key == "heavy" else LABEL)
            self.row_y.append(int(y) + 3)
            y += step
        y = int(y) + 2
        font.FONT.draw(s, "ОСНАЩЕНИЕ", bx + 5, y, LABEL)
        y += 10
        for i, cat in enumerate(parts_data.CATEGORIES[:9]):
            pid = lo.equip.get(cat["id"])
            x = bx + 4 + i * cell
            s.fill((10, 10, 10), (x, y, cell - 1, cell - 1))
            if pid:
                part = parts_data.PART_BY_ID[pid]
                sz = cell - 3
                s.blit(pygame.transform.smoothscale(icon(part["icon"]), (sz, sz)), (x + 1, y + 1))
                s.fill(parts_data.RARITY[part["rarity"]]["col"], (x, y + cell, cell - 1, 1))
        self.lamp_x = bx + bw - 8
        # табличка с названием самолёта
        s.fill(BRASS, (14, H - 28, LW - 28, 15))
        s.fill(BRASS_D, (14, H - 14, LW - 28, 1))
        font.FONT.draw(s, lo.plane["short"].upper(), LW // 2, H - 24, (40, 30, 16), shadow=None, align="center")

    def _build_right(self):
        s = self.right = self._panel(RW, 4)
        s.fill((8, 8, 8), (0, 0, 2, H))
        R, RWi = 10, RW - 20
        self.R, self.RWi = R, RWi
        font.FONT.draw(s, "СЧЁТ", R, 12, LABEL)
        cw = min(12, RWi // 8 - 1)
        self.d_score = Drum(R + (RWi - 8 * (cw + 1)) // 2 + 1, 22, 8, cw=cw)
        font.FONT.draw(s, "МОНЕТЫ", R, 46, LABEL)
        font.FONT.draw(s, "СБИТО", R + RWi, 46, LABEL, align="right")
        self.d_coins = Drum(R, 56, 5, big=False, col=(240, 200, 80))
        self.d_kills = Drum(R + RWi - 3 * 9 + 1, 56, 3, big=False)
        for d in (self.d_score, self.d_coins, self.d_kills):
            d.draw_frame(s)
        rr = min(26, RWi // 2 - 6)
        self.g_combo = Gauge(RW // 2, 79 + rr, rr, "КОМБО", small=True)
        self.g_combo.draw_face(s)
        self.combo_bar_y = 79 + 2 * rr + 6
        self.extra_y = self.combo_bar_y + 6
        # бирка задания
        self.tag = pygame.Rect(R - 2, self.extra_y + 18, RWi + 4, 0)
        gr = 24
        self.g_route = Gauge(RW // 2, H - 12 - gr - 8, gr, "ПУТЬ", small=True)
        self.g_route.draw_face(s)
        self.tag.height = self.g_route.cy - gr - 12 - self.tag.top
        s.fill(ui.PAPER, self.tag)
        pygame.draw.rect(s, (120, 100, 60), self.tag, 1)
        pygame.draw.circle(s, (60, 60, 60), (self.tag.centerx, self.tag.top + 6), 2)
        tw = self.tag.width - 10
        self.tag_w = tw
        y = self.tag.top + 12
        font.FONT.draw(s, f"ЗАДАНИЕ {self.m['id']}", R + 3, y, INK_RED, shadow=None)
        y += 11
        for ln in font.FONT.wrap(self.m["name"].upper(), tw)[:2]:
            font.FONT.draw(s, ln, R + 3, y, INK, shadow=None)
            y += 10
        self.tag_dyn_y = y + 4
        wt = data_weather(self.m).upper()
        lines = [wt] if font.FONT.size(wt)[0] <= tw else font.FONT.wrap(wt.split(" · ", 1)[-1], tw)[:2]
        self.tag_bottom = self.tag.bottom - 11 - 10 * (len(lines) - 1)
        for i, ln in enumerate(lines):
            font.FONT.draw(s, ln, R + 3, self.tag_bottom + i * 10, INK2, shadow=None)

    # ---------------- кадр ----------------
    def _wrap(self, text, width):
        key = (text, width)
        r = self._wrap_cache.get(key)
        if r is None:
            if len(self._wrap_cache) > 200:
                self._wrap_cache.clear()
            r = self._wrap_cache[key] = font.FONT.wrap(text, width)
        return r

    def draw(self, s):
        w = self.w
        p = w.player
        lo = self.lo
        dt = max(0.0, min(0.1, w.t - self.last_t))
        self.last_t = w.t
        blink = int(w.t * 4) % 2 == 0
        s.blit(self.left, (0, 0))
        s.blit(self.right, (FIELD_R, 0))
        # ---- левая панель ----
        frac = max(0.0, p.hp) / lo.max_hp
        crit = frac <= 0.25
        col = (255, 90, 70) if crit else DIGIT
        if crit and not blink:
            col = (255, 255, 255)
        self.g_armor.draw(s, 0, frac, dt, str(int(max(0, p.hp))), col)
        self.g_wep.draw(s, 0, p.wep / lo.wep_cap, dt)
        _lamp(s, self.g_wep.cx, self.g_wep.cy - self.g_wep.r + 8, p.wep_on, LAMP_ORANGE, 2)
        rc = 1 - p.roll_cd / lo.roll_cd if lo.roll_cd else 1
        self.g_roll.draw(s, 0, rc, dt)
        _lamp(s, self.g_roll.cx, self.g_roll.cy - self.g_roll.r + 8, rc >= 1, LAMP_GREEN, 2)
        lx = self.lamp_x
        for (key, _), y in zip(self.rows, self.row_y):
            if key == "strike":
                n = min(9, max(lo.strikes, p.strikes))
                self._lamps(s, lx, y, n, p.strikes, LAMP_AMBER)
            elif key == "power":
                self._lamps(s, lx, y, min(5, lo.power_max), p.power, LAMP_RED)
            elif key == "special":
                self._lamps(s, lx, y, 5, lo.special_lv, LAMP_ORANGE, r=3)
            elif key == "shield":
                self._lamps(s, lx, y, min(5, lo.shield), p.shield, LAMP_BLUE)
            elif key == "heavy":
                _lamp(s, lx, y, p.heavy_cd < 0.25 or p.heavy_cd > 1.2, LAMP_ORANGE)
            elif key == "damage":
                _lamp(s, lx, y, crit and blink, LAMP_RED)
        # ---- правая панель ----
        ox = FIELD_R
        self.d_score.draw(s, ox, w.score)
        coins = int(w.coins)
        if coins >= 10 ** self.d_coins.digits:
            self.d_coins.digits = len(str(coins))
        self.d_coins.draw(s, ox, coins)
        self.d_kills.draw(s, ox, min(999, w.kills))
        mult = 1 + min(w.combo, 30) // 6
        self.g_combo.draw(s, ox, (mult - 1) / 5, dt, f"×{mult}", (240, 200, 80) if mult > 1 else DIGIT)
        if w.combo > 1:
            bw = 2 * self.g_combo.r
            s.fill((20, 20, 20), (ox + RW // 2 - bw // 2, self.combo_bar_y, bw, 2))
            s.fill((240, 200, 80), (ox + RW // 2 - bw // 2, self.combo_bar_y, int(bw * min(1, w.combo_t / lo.combo_window)), 2))
            font.FONT.draw(s, str(w.combo), ox + RW // 2 + self.g_combo.r + 4, self.g_combo.cy - 3, LABEL,
                           align="left")
        # трофеи и снабжение
        R = ox + self.R
        y = self.extra_y
        if w.crates:
            s.blit(icon("crate"), (R - 2, y - 2))
            font.FONT.draw(s, f"× {w.crates}", R + 16, y + 3, (240, 200, 80))
        if lo.supply:
            font.FONT.draw(s, f"СНАБЖ. {int(w.supply_t)}", R + self.RWi, y + 3, (140, 220, 140), align="right")
        self._draw_objective(s, R)
        prog = min(1.0, max(0.0, (w.t - 1.5) / w.duration))
        if w.state in ("warn", "boss", "clear", "wrap"):
            prog = 1.0
        self.g_route.draw(s, ox, prog, dt, f"{int(prog * 100)}")
        if self.m.get("boss"):
            g = self.g_route
            on = w.boss is not None or (w.state == "warn" and blink)
            _lamp(s, ox + g.cx + g.r + 6, g.cy - g.r + 2, on, LAMP_RED, 3)
            font.FONT.draw(s, "БОСС", ox + g.cx + g.r + 6, g.cy - g.r + 8, LABEL_D, align="center")

    def _lamps(self, s, rx, y, n, lit, col, r=4):
        if n > 5:
            r = 2
        step = 2 * r + 4 if n <= 5 else 6
        for i in range(n):
            _lamp(s, rx - (n - 1 - i) * step, y, i < lit, col, r)

    def _draw_objective(self, s, R):
        rows = self.w.objective.hud()
        tw = self.tag_w
        y = self.tag_dyn_y
        limit = self.tag_bottom - 2
        hints = []
        for text, frac in rows:
            if text.startswith("ЦЕЛЬ"):
                font.FONT.draw(s, text.replace("ЦЕЛЬ: ", ""), R + 3, y, INK_RED, shadow=None)
                y += 11
                continue
            if text and frac is None:
                hints.append(text)
                continue
            if text:
                for ln in self._wrap(text, tw)[:2]:
                    font.FONT.draw(s, ln, R + 3, y, INK, shadow=None)
                    y += 10
            if frac is not None:
                frac = max(0.0, min(1.0, frac))
                h = 4 if text else 2
                good = TAG_OK if (text or frac > 0.4) else INK_RED
                s.fill(TAG_BAR, (R + 3, y, tw, h))
                s.fill(good, (R + 3, y, int(tw * frac), h))
                y += h + (4 if text else 2)
        y += 3
        for text in hints:
            for ln in self._wrap(text, tw):
                if y + 8 > limit:
                    return
                font.FONT.draw(s, ln, R + 3, y, INK2, shadow=None)
                y += 10


ORANGE_TEXT = (240, 150, 60)
