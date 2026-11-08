"""Итоги вылета: статистика, звёзды, награды, открытия."""
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data
from ..config import W, H
from ..util import fmt_money
from .common import backdrop, dim, top_bar, bottom_hint
from ..icons_proxy import get as icon


class DebriefScene(Scene):
    music = "hangar"

    def __init__(self, app, res, lo):
        super().__init__(app)
        self.res = res
        self.lo = lo
        sv = app.save
        before = sv.max_mission_done()
        self.total = res["coins"] + res["reward"]
        sv.add_coins(self.total)
        st = sv.d["stats"]
        st["kills"] += res["kills"]
        st["ground"] += res["ground"]
        if res["victory"]:
            st["bosses"] += 1
            sv.record_mission(res["mission"], res["stars"], res["score"])
        sv.write()
        after = sv.max_mission_done()
        self.unlocks = []
        if after > before:
            for p in data.PLANES:
                if before < p["unlock"] <= after:
                    self.unlocks.append(("САМОЛЁТ", p["short"], p["id"]))
            for m in data.MODULES:
                if before < m["unlock"] <= after:
                    self.unlocks.append(("МОДУЛЬ", m["name"], m["icon"]))
        self.rows = [
            ("Сбито / уничтожено", f"{res['kills']}"),
            ("Наземных целей", f"{res['ground']}"),
            ("Поражено целей", f"{int(res['ratio'] * 100)}%"),
            ("Получено урона", f"{int(res['dmg_frac'] * 100)}%"),
            ("Макс. комбо", f"{res['combo']}"),
            ("Счёт", f"{res['score']}"),
        ]
        self.shown_coins = 0.0
        self.star_shown = 0
        self.star_t = 1.2
        self.sel = 0
        self.hit = ui.Hit()

    def update(self, dt, inp):
        backdrop().update(dt)
        if self.shown_coins < self.total and self.t > 0.8:
            step = max(1.0, self.total * dt * 0.8)
            self.shown_coins = min(self.total, self.shown_coins + step)
            if int(self.t * 20) % 2:
                audio.play("coin", 0.25)
        if self.star_shown < self.res["stars"]:
            self.star_t -= dt
            if self.star_t <= 0:
                self.star_shown += 1
                self.star_t = 0.45
                audio.play("power")
        opts = ["next", "retry", "hangar"]
        if inp.pressed("left") or inp.pressed("up"):
            self.sel = (self.sel - 1) % 3
            audio.play("move")
        if inp.pressed("right") or inp.pressed("down"):
            self.sel = (self.sel + 1) % 3
            audio.play("move")
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved:
            self.sel = k
        if inp.pressed("confirm") or (inp.click and k is not None):
            if self.shown_coins < self.total:
                self.shown_coins = self.total
                self.star_shown = self.res["stars"]
                return
            audio.play("click")
            o = opts[self.sel]
            if o == "next":
                from .campaign import CampaignScene
                nxt = self.res["mission"] + (1 if self.res["victory"] else 0)
                self.app.switch(CampaignScene(self.app, min(nxt, len(data.MISSIONS))))
            elif o == "retry":
                from .battle import LoadingScene
                self.app.switch(LoadingScene(self.app, data.MISSION_BY_ID[self.res["mission"]]))
            else:
                from .hangar import WorkshopScene
                self.app.switch(WorkshopScene(self.app))
        if inp.pressed("back"):
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app))

    def draw(self, s):
        backdrop().draw(s)
        dim(s, 150)
        res = self.res
        sv = self.app.save
        top_bar(s, "ИТОГИ ВЫЛЕТА", sv)
        m = data.MISSION_BY_ID[res["mission"]]
        r = pygame.Rect(W // 2 - 220, 34, 440, 290)
        ui.panel(s, r, "olive")
        title = "МИССИЯ ВЫПОЛНЕНА" if res["victory"] else "МИССИЯ ПРОВАЛЕНА"
        font.BIG.draw(s, title, r.centerx, r.top + 10, ui.YELLOW if res["victory"] else ui.RED, align="center")
        font.FONT.draw(s, f"{m['id']}. {m['name']}", r.centerx, r.top + 30, ui.WHITE, align="center")
        # звёзды
        for k in range(3):
            on = k < self.star_shown
            s.blit(icon("star" if on else "star_off", 2), (r.centerx - 54 + k * 38, r.top + 44))
        # таблица
        tr = pygame.Rect(r.left + 12, r.top + 84, 210, 130)
        ui.panel(s, tr, "dark")
        for i, (a, b) in enumerate(self.rows):
            if self.t < 0.3 + i * 0.12:
                continue
            font.FONT.draw(s, a.upper(), tr.left + 8, tr.top + 10 + i * 19, ui.GREY)
            font.FONT.draw(s, b, tr.right - 8, tr.top + 10 + i * 19, ui.WHITE, align="right")
        # деньги
        cr = pygame.Rect(r.left + 228, r.top + 84, 200, 130)
        ui.panel(s, cr, "dark")
        font.FONT.draw(s, "СОБРАНО В БОЮ", cr.left + 8, cr.top + 10, ui.GREY)
        ui.coins(s, cr.right - 8, cr.top + 10, res["coins"], align="right")
        font.FONT.draw(s, "НАГРАДА ЗА МИССИЮ", cr.left + 8, cr.top + 28, ui.GREY)
        ui.coins(s, cr.right - 8, cr.top + 28, res["reward"], align="right")
        if not res["victory"]:
            font.FONT.draw(s, "(только при победе)", cr.right - 8, cr.top + 40, ui.DGREY, align="right")
        s.fill(ui.GREY, (cr.left + 8, cr.top + 54, cr.width - 16, 1))
        font.FONT.draw(s, "ИТОГО", cr.left + 8, cr.top + 64, ui.YELLOW)
        font.BIG.draw(s, fmt_money(int(self.shown_coins)), cr.right - 8, cr.top + 60, ui.YELLOW, align="right")
        font.FONT.draw(s, "НА СЧЕТУ", cr.left + 8, cr.top + 92, ui.GREY)
        ui.coins(s, cr.right - 8, cr.top + 92, sv.coins, align="right")
        font.FONT.draw(s, self.lo.plane["short"], cr.left + 8, cr.top + 112, ui.GREY)
        # открытия
        ur = pygame.Rect(r.left + 12, r.top + 220, r.width - 24, 34)
        if self.unlocks:
            ui.panel(s, ur, "red", rivets=False)
            font.FONT.draw(s, "ОТКРЫТО:", ur.left + 8, ur.top + 6, ui.YELLOW)
            x = ur.left + 8
            for kind, name, ref in self.unlocks[:5]:
                if kind == "САМОЛЁТ":
                    img = assets.player[ref].get(0, 0)
                    img = pygame.transform.scale(img, (img.get_width() * 2 // 3, img.get_height() * 2 // 3))
                else:
                    img = icon(ref)
                s.blit(img, (x, ur.top + 16))
                font.FONT.draw(s, name.upper()[:16], x + img.get_width() + 3, ur.top + 20, ui.WHITE)
                x += img.get_width() + 3 + font.FONT.size(name.upper()[:16])[0] + 10
        else:
            ui.panel(s, ur, "dark", rivets=False)
            tip = ("Совет: улучшайте самолёт в Мастерской — каждая ветка меняет стиль игры."
                   if not res["victory"] else "Отличная работа, пилот! Новые миссии ждут на карте.")
            font.FONT.draw(s, tip, ur.centerx, ur.top + 13, ui.GREY, align="center")
        self.hit.clear()
        names = ("К КАРТЕ", "ПОВТОРИТЬ", "МАСТЕРСКАЯ")
        for i, n in enumerate(names):
            br = pygame.Rect(r.left + 12 + i * 142, r.bottom - 30, 132, 22)
            ui.button(s, br, n, "hover" if i == self.sel else "normal")
            self.hit.add(br, i)
        bottom_hint(s, "СТРЕЛКИ - ВЫБОР  ENTER - ДАЛЕЕ")
