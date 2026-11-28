"""Общие элементы экранов меню: анимированный фон, верхняя панель."""
import math
import random
import pygame

from .. import assets, font, ui
from ..config import W, H
from ..gfx import terrain as TR
from ..util import fmt_money

_backdrop = None


class Backdrop:
    """Прокручивающаяся местность с облаками и пролетающими звеньями."""

    def __init__(self):
        self.T = TR.generate("normandy", 1400, W, seed=77)
        dark = pygame.Surface(self.T.surface.get_size())
        dark.fill((150, 150, 160))
        self.T.surface.blit(dark, (0, 0), special_flags=pygame.BLEND_MULT)
        self.scroll = 0.0
        self.clouds = [[random.uniform(-60, W), random.uniform(-60, H), random.randrange(4), random.uniform(1.2, 2)]
                       for _ in range(7)]
        self.flights = []
        self.ft = 1.0
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        self.scroll = (self.scroll + 18 * dt) % (self.T.length - H)
        for c in self.clouds:
            c[1] += 18 * c[3] * dt
            if c[1] > H + 10:
                c[0], c[1] = random.uniform(-60, W), -80
        self.ft -= dt
        if self.ft <= 0:
            self.ft = random.uniform(5, 9)
            pid = random.choice(list(assets.player.keys()))
            x = random.uniform(60, W - 60)
            n = random.choice((1, 3))
            self.flights.append([pid, x, H + 40, n])
        for f in self.flights:
            f[2] -= 55 * dt
        self.flights = [f for f in self.flights if f[2] > -80]

    def draw(self, s):
        L = self.T.length
        top = L - int(self.scroll) - H
        s.blit(self.T.surface, (0, 0), (0, top, W, H))
        for c in self.clouds:
            s.blit(assets.cloud_shadows[c[2]], (int(c[0] + 30), int(c[1] + 40)))
        for pid, x, y, n in self.flights:
            sp = assets.player[pid]
            for k in range(n):
                ox = (k - (n - 1) / 2) * 34
                oy = abs(k - (n - 1) / 2) * 22
                s.blit(sp.shadow, (int(x + ox - sp.w / 2 + 14), int(y + oy - sp.h / 2 + 20)))
                s.blit(sp.get(0, int(self.t * 30)), (int(x + ox - sp.w / 2), int(y + oy - sp.h / 2)))
        for c in self.clouds:
            s.blit(assets.clouds[c[2]], (int(c[0]), int(c[1])))


def backdrop():
    global _backdrop
    if _backdrop is None:
        _backdrop = Backdrop()
    return _backdrop


def top_bar(s, title, save, sub=None):
    ui.panel(s, (0, 0, W, 24), "dark", rivets=False)
    s.fill(ui.YELLOW, (0, 23, W, 1))
    tw = font.BIG.draw(s, title, 10, 5, ui.YELLOW)
    if save.d.get("sandbox"):
        ui.tab(s, 18 + tw, 6, "ПЕСОЧНИЦА", ui.GREEN)
    x = W - 10
    w = ui.coins(s, x, 9, save.coins, align="right")
    x -= w + 18
    from .. import campaign_data as C
    tot = f"{save.total_stars()}/{len(C.MISSIONS) * 3}"
    font.FONT.draw(s, tot, x, 9, ui.WHITE, align="right")
    from ..icons_proxy import get
    s.blit(get("star"), (x - font.FONT.size(tot)[0] - 18, 3))
    if sub:
        font.FONT.draw(s, sub, W // 2 + 40, 9, ui.GREY, align="center")


def bottom_hint(s, text):
    ui.panel(s, (0, H - 16, W, 16), "dark", rivets=False)
    font.FONT.draw(s, text, W // 2, H - 11, ui.GREY, shadow=None, align="center")


def dim(s, a=120):
    ov = pygame.Surface((W, H), pygame.SRCALPHA)
    ov.fill((10, 12, 16, a))
    s.blit(ov, (0, 0))


class Menu:
    """Вертикальный список кнопок с клавиатурой и мышью."""

    def __init__(self, items, x, y, w=170, h=22, gap=6):
        self.items = items  # [(text, key, enabled)]
        self.x, self.y, self.w, self.h, self.gap = x, y, w, h, gap
        self.sel = 0
        self.hit = ui.Hit()

    def update(self, inp):
        from .. import audio
        n = len(self.items)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved:
            if k != self.sel:
                audio.play("move", 0.5)
            self.sel = k
        if inp.pressed("confirm") or (inp.click and k is not None):
            if inp.click and k is not None:
                self.sel = k
            it = self.items[self.sel]
            if len(it) > 2 and not it[2]:
                audio.play("deny")
                return None
            audio.play("click")
            return it[1]
        return None

    def draw(self, s):
        self.hit.clear()
        for i, it in enumerate(self.items):
            r = (self.x, self.y + i * (self.h + self.gap), self.w, self.h)
            enabled = len(it) < 3 or it[2]
            st = "hover" if i == self.sel else ("normal" if enabled else "disabled")
            icon = it[3] if len(it) > 3 else None
            ui.button(s, r, it[0], st, icon=icon)
            self.hit.add(r, i)
