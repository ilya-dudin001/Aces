"""Песочница: «Снабжение» — трофейные ящики и наём пилотов высших рангов."""
import pygame

from ..app import Scene
from .. import ui, font, audio, parts_data as PD, progress, sandbox as SB
from ..config import W, H
from ..util import fmt_money
from .common import top_bar, bottom_hint, backdrop, dim
from ..icons_proxy import get as icon


class SandboxShopScene(Scene):
    music = "hangar"

    def __init__(self, app):
        super().__init__(app)
        self.sel = 0
        self.hit = ui.Hit()
        self.log = []  # [(icon, текст, цвет)]
        self.msg = ""
        self.msg_t = 0.0

    def items(self):
        sv = self.app.save
        lv = sv.pilot_level()
        out = [("crate1", "ТРОФЕЙНЫЙ ЯЩИК", SB.CRATE_PRICE, "crate", True),
               ("crate10", "10 ТРОФЕЙНЫХ ЯЩИКОВ", SB.CRATE_PRICE * 10, "crate", True)]
        for r in SB.PILOT_RANKS:
            out.append(("hire:" + r["id"], f"{r['name'].upper()} · УР. {r['level']}", r["price"], "pilot",
                        lv < r["level"]))
        out.append(("back", "НАЗАД", 0, None, True))
        return out

    def say(self, m):
        self.msg, self.msg_t = m, 2.5

    def act(self, key):
        sv = self.app.save
        if key == "back":
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 6))
            return
        if key.startswith("crate"):
            n = 10 if key == "crate10" else 1
            if not sv.spend(SB.CRATE_PRICE * n):
                audio.play("deny")
                self.say("НЕДОСТАТОЧНО МОНЕТ")
                return
            for _ in range(n):
                r = progress.open_crate(sv, chapter=5)
                part = PD.PART_BY_ID[r["part"]]
                col = PD.RARITY[part["rarity"]]["col"]
                txt = {"new": "НОВАЯ", "up": "УЛУЧШЕНА", "max": f"МАКС. +{r['coins']}"}[r["result"]]
                self.log.insert(0, (part["icon"], f"{part['name'].upper()[:24]} · {txt}", col))
            self.log = self.log[:12]
            got = progress.check_achievements(sv)
            sv.write()
            audio.play("buy")
            self.say(("ЯЩИК ОТКРЫТ" if n == 1 else "ЯЩИКИ ОТКРЫТЫ") +
                     (f" · ДОСТИЖЕНИЕ: {got[0][0]['name'].upper()}" if got else ""))
            return
        rank = next(r for r in SB.PILOT_RANKS if "hire:" + r["id"] == key)
        if sv.pilot_level() >= rank["level"]:
            audio.play("deny")
            self.say("ПИЛОТ УЖЕ ЭТОГО УРОВНЯ ИЛИ ВЫШЕ")
            return
        txt = SB.hire(sv, rank)
        if not txt:
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО МОНЕТ")
            return
        progress.check_achievements(sv)
        sv.write()
        audio.play("power")
        self.log.insert(0, ("pilot", txt, ui.YELLOW))
        self.say("НАНЯТ: " + txt + " · РАСПРЕДЕЛИТЕ ОЧКИ НАВЫКОВ")

    def update(self, dt, inp):
        backdrop().update(dt)
        if self.msg_t > 0:
            self.msg_t -= dt
        items = self.items()
        n = len(items)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved:
            self.sel = k
        if inp.pressed("confirm") or (inp.click and k is not None):
            if inp.click and k is not None:
                self.sel = k
            self.act(items[self.sel][0])
        elif inp.pressed("back"):
            self.act("back")

    def draw(self, s):
        sv = self.app.save
        backdrop().draw(s)
        dim(s, 150)
        top_bar(s, "СНАБЖЕНИЕ", sv)
        lr = pygame.Rect(16, 34, 300, H - 58)
        ui.panel(s, lr, "olive")
        ui.tab(s, lr.left + 6, lr.top + 6, "ЗАКАЗ")
        self.hit.clear()
        for i, (key, name, price, ic, ok) in enumerate(self.items()):
            r = pygame.Rect(lr.left + 8, lr.top + 22 + i * 33, lr.width - 16, 29)
            sel = i == self.sel
            ui.panel(s, r, "sel" if sel else ("dark" if not ok else "olive"), rivets=False)
            if sel:
                s.fill(ui.AMBER, (r.left, r.top, 2, r.height))
            if ic:
                s.blit(icon(ic), (r.left + 6, r.top + 6))
            col = ui.YELLOW if sel else (ui.WHITE if ok else ui.DGREY)
            font.FONT.draw(s, name, r.left + 28 if ic else r.centerx, r.top + 6, col,
                           align="left" if ic else "center")
            if price:
                if ok:
                    ui.coins(s, r.left + 32, r.top + 17, price, ui.YELLOW if sv.coins >= price else ui.RED)
                else:
                    font.FONT.draw(s, "УЖЕ ДОСТИГНУТ", r.left + 28, r.top + 17, ui.DGREY)
            self.hit.add(r, i)
        rr = pygame.Rect(324, 34, W - 340, H - 58)
        ui.panel(s, rr, "dark")
        ui.tab(s, rr.left + 6, rr.top + 6, "ПОЛУЧЕНО")
        x0 = rr.left + 10
        y = rr.top + 22
        lv = sv.pilot_level()
        font.FONT.draw(s, f"ПИЛОТ: УРОВЕНЬ {lv}/40 · СВОБОДНЫХ ОЧКОВ НАВЫКОВ: {sv.perk_points()}", x0, y,
                       ui.GREEN if sv.perk_points() else ui.GREY)
        y += 14
        if not self.log:
            font.FONT.draw_wrapped(s, "Трофейные ящики дают случайные детали любой редкости, включая легендарные. "
                                      "Наёмный пилот сразу получает уровень и очки навыков — распределите их "
                                      "в разделе «Пилот».", x0, y + 4, rr.width - 20, ui.GREY, gap=10)
        for ic, txt, col in self.log:
            ui.glass(s, (x0, y, 18, 18), (24, 28, 30))
            s.blit(icon(ic), (x0 + 1, y + 1))
            font.FONT.draw(s, txt, x0 + 24, y + 6, col)
            y += 21
        if self.msg_t > 0:
            ui.panel(s, (rr.left, H - 46, rr.width, 20), "red", rivets=False)
            font.FONT.draw(s, self.msg[:60], rr.centerx, H - 40, ui.WHITE, align="center")
        bottom_hint(s, "ВВЕРХ/ВНИЗ - ВЫБОР   ENTER - КУПИТЬ   ESC - НАЗАД")
