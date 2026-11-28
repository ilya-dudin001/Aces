"""Итоги вылета: статистика, звёзды, монеты, опыт, трофеи, достижения."""
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data, parts_data, progress, pilot_data
from .. import campaign_data as C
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
        self.lv_before = sv.pilot_level()
        self.xp_before = pilot_data.level_from_xp(sv.d["pilot"]["xp"])
        self.sum = progress.apply_result(sv, res)
        self.total = res["coins"] + res["reward"]
        self.rows = [
            ("Сбито / уничтожено", f"{res['kills']}"),
            ("Наземных целей", f"{res['ground']}"),
            ("Поражено целей", f"{int(res['ratio'] * 100)}%"),
            ("Получено урона", f"{int(res['dmg_frac'] * 100)}%"),
            ("Макс. комбо", f"{res['combo']}"),
            ("Счёт", f"{res['score']}"),
        ]
        self.items = []
        for c in self.sum["crates"]:
            p = parts_data.PART_BY_ID[c["part"]]
            tag = {"new": "НОВАЯ", "up": "+1 УР.", "max": f"+{c['coins']}"}[c["result"]]
            self.items.append((p["icon"], p["name"], parts_data.RARITY[p["rarity"]]["col"], tag))
        for a, txt in self.sum["achievements"]:
            self.items.append(("medal", "Достижение: " + a["name"], ui.YELLOW, txt))
        for kind, name, ref in self.sum["unlocks"]:
            if kind == "МОЖНО ИЗУЧИТЬ":
                self.items.append((ref, name, ui.BLUE, "можно изучить"))
            else:
                self.items.append((ref, "Открыта: " + name, ui.GREEN, kind.lower()))
        if self.sum["chapter_done"]:
            self.items.insert(0, ("map", "Глава пройдена!", ui.YELLOW, "новая глава"))
        self.shown_coins = 0.0
        self.star_shown = 0
        self.star_t = 1.2
        self.sel = 0
        self.hit = ui.Hit()
        if self.sum["levels"]:
            app.save.write()

    def update(self, dt, inp):
        backdrop().update(dt)
        if self.shown_coins < self.total and self.t > 0.8:
            self.shown_coins = min(self.total, self.shown_coins + max(1.0, self.total * dt * 0.8))
            if int(self.t * 20) % 2:
                audio.play("coin", 0.25)
        if self.star_shown < self.res["stars"]:
            self.star_t -= dt
            if self.star_t <= 0:
                self.star_shown += 1
                self.star_t = 0.45
                audio.play("power")
        opts = ["next", "retry", "research"]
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
            m = C.MISSION_BY_ID[self.res["mission"]]
            if o == "next":
                from .campaign import ChapterScene, ChapterSelectScene
                if self.sum["chapter_done"] and m["chapter"] < len(C.CHAPTERS):
                    self.app.switch(ChapterSelectScene(self.app, m["chapter"] + 1))
                else:
                    self.app.switch(ChapterScene(self.app, m["chapter"]))
            elif o == "retry":
                from .battle import LoadingScene
                self.app.switch(LoadingScene(self.app, m))
            else:
                from .research import ModulesScene
                self.app.switch(ModulesScene(self.app, self.sum["plane"]))
        if inp.pressed("back"):
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app))

    def draw(self, s):
        backdrop().draw(s)
        dim(s, 150)
        res = self.res
        sv = self.app.save
        top_bar(s, "ИТОГИ ВЫЛЕТА", sv)
        m = C.MISSION_BY_ID[res["mission"]]
        r = pygame.Rect(W // 2 - 240, 30, 480, 306)
        ui.panel(s, r, "olive")
        title = "МИССИЯ ВЫПОЛНЕНА" if res["victory"] else "МИССИЯ ПРОВАЛЕНА"
        font.BIG.draw(s, title, r.centerx, r.top + 8, ui.YELLOW if res["victory"] else ui.RED, align="center")
        font.FONT.draw(s, f"{m['id']}. {m['name']}", r.centerx, r.top + 27, ui.WHITE, align="center")
        for k in range(3):
            s.blit(icon("star" if k < self.star_shown else "star_off", 2), (r.centerx - 54 + k * 38, r.top + 38))
        tr = pygame.Rect(r.left + 10, r.top + 74, 200, 112)
        ui.panel(s, tr, "dark")
        for i, (a, b) in enumerate(self.rows):
            if self.t < 0.3 + i * 0.12:
                continue
            font.FONT.draw(s, a.upper(), tr.left + 8, tr.top + 8 + i * 17, ui.GREY)
            font.FONT.draw(s, b, tr.right - 8, tr.top + 8 + i * 17, ui.WHITE, align="right")
        cr = pygame.Rect(r.left + 216, r.top + 74, r.width - 226, 112)
        ui.panel(s, cr, "dark")
        font.FONT.draw(s, "СОБРАНО В БОЮ", cr.left + 8, cr.top + 8, ui.GREY)
        ui.coins(s, cr.right - 8, cr.top + 8, res["coins"], align="right")
        font.FONT.draw(s, "НАГРАДА ЗА МИССИЮ", cr.left + 8, cr.top + 22, ui.GREY)
        ui.coins(s, cr.right - 8, cr.top + 22, res["reward"], align="right")
        s.fill(ui.GREY, (cr.left + 8, cr.top + 36, cr.width - 16, 1))
        font.FONT.draw(s, "ИТОГО", cr.left + 8, cr.top + 44, ui.YELLOW)
        font.BIG.draw(s, fmt_money(int(self.shown_coins)), cr.right - 8, cr.top + 40, ui.YELLOW, align="right")
        # опыт
        xp = self.sum["xp"]
        k = min(1.0, self.t / 1.5)
        lv, cur, need = pilot_data.level_from_xp(sv.d["pilot"]["xp"] - int(xp * (1 - k)))
        font.FONT.draw(s, f"ОПЫТ ПИЛОТА +{int(xp * k)}", cr.left + 8, cr.top + 64, ui.BLUE)
        font.FONT.draw(s, f"УР. {lv}", cr.right - 8, cr.top + 64, ui.WHITE, align="right")
        ui.bar(s, cr.left + 8, cr.top + 76, cr.width - 16, 6, cur / need, ui.BLUE, segments=10)
        pshort = data.PLANE_BY_ID[self.sum["plane"]]["short"]
        s.blit(icon("xp"), (cr.left + 5, cr.top + 84))
        font.FONT.draw(s, f"ОПЫТ {pshort} +{int(self.sum['plane_xp'] * k)}", cr.left + 22, cr.top + 89, ui.BLUE)
        s.blit(icon("fxp"), (cr.right - 52, cr.top + 84))
        font.FONT.draw(s, f"+{int(self.sum['free_xp'] * k)}", cr.right - 8, cr.top + 89, ui.GREEN, align="right")
        if self.sum["levels"] and k >= 1 and ui.blink(self.t, 0.6):
            font.FONT.draw(s, f"НОВЫЙ УРОВЕНЬ! +{self.sum['levels']} ОЧК. НАВЫКОВ", cr.centerx, cr.top + 101,
                           ui.GREEN, align="center")
        elif res.get("crates"):
            font.FONT.draw(s, f"ЯЩИКОВ В БОЮ: {res['crates']}", cr.centerx, cr.top + 101, ui.GREY, align="center")
        # трофеи и открытия
        ir = pygame.Rect(r.left + 10, r.top + 192, r.width - 20, 76)
        ui.panel(s, ir, "dark")
        font.FONT.draw(s, "ТРОФЕИ И НАГРАДЫ", ir.left + 8, ir.top + 6, ui.YELLOW)
        if not self.items:
            tip = ("Совет: прокачивайте оснащение и навыки пилота — это меняет стиль игры."
                   if not res["victory"] else "Трофейные ящики падают с крупных целей и боссов.")
            font.FONT.draw(s, tip, ir.centerx, ir.top + 36, ui.GREY, align="center")
        for i, (ic, name, col, tag) in enumerate(self.items[:6]):
            if self.t < 1.0 + i * 0.25:
                continue
            x = ir.left + 8 + (i % 2) * (ir.width // 2)
            y = ir.top + 18 + (i // 2) * 19
            s.blit(icon(ic), (x, y))
            font.FONT.draw(s, name[:30], x + 20, y + 1, col)
            font.FONT.draw(s, tag.upper()[:28], x + 20, y + 10, ui.GREY)
        if len(self.items) > 6:
            font.FONT.draw(s, f"+ ЕЩЁ {len(self.items) - 6}", ir.right - 8, ir.top + 6, ui.GREY, align="right")
        self.hit.clear()
        for i, n in enumerate(("К КАРТЕ", "ПОВТОРИТЬ", "ИССЛЕДОВАНИЯ")):
            br = pygame.Rect(r.left + 10 + i * 155, r.bottom - 30, 150, 22)
            ui.button(s, br, n, "hover" if i == self.sel else "normal")
            self.hit.add(br, i)
        bottom_hint(s, "СТРЕЛКИ - ВЫБОР  ENTER - ДАЛЕЕ")
