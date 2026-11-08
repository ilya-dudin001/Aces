"""Ангар (магазин самолётов), мастерская (улучшения) и модули."""
import math
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data
from ..config import W, H
from ..util import fmt_money, shade
from .common import top_bar, bottom_hint
from ..icons_proxy import get as icon
from ..game.loadout import Loadout

HANGAR_BG = None


def hangar_bg():
    """Фон ангара: бетонный пол с разметкой и фермы перекрытия."""
    global HANGAR_BG
    if HANGAR_BG is None:
        from ..util import hash2, vnoise
        s = pygame.Surface((W, H))
        for y in range(H):
            for x in range(0, W, 2):
                n = vnoise(x * 0.05, y * 0.05, 3) * 0.6 + hash2(x // 2, y, 1) * 0.4
                v = int(46 + n * 14)
                s.fill((v, v + 2, v - 2), (x, y, 2, 1))
        for x in range(0, W, 64):
            s.fill((36, 38, 34), (x, 0, 2, H))
        for y in range(0, H, 64):
            s.fill((36, 38, 34), (0, y, W, 2))
        HANGAR_BG = s
    return HANGAR_BG


def stat_rows(p, lo=None):
    """Значения характеристик для сравнительных шкал."""
    maxv = dict(hp=220, speed=180, fire=230, rof=15, slots=4)
    fire = p["dmg"] * p["rof"]
    rows = [("Броня", p["hp"], lo.max_hp if lo else p["hp"], maxv["hp"], ui.GREEN),
            ("Скорость", p["speed"], lo.speed if lo else p["speed"], maxv["speed"], ui.BLUE),
            ("Огневая мощь", fire, lo.dmg * lo.rof if lo else fire, maxv["fire"], ui.RED),
            ("Скорострельность", p["rof"], lo.rof if lo else p["rof"], maxv["rof"], ui.ORANGE),
            ("Слоты модулей", p["slots"], p["slots"], maxv["slots"], ui.YELLOW)]
    return rows


def draw_plane_big(s, pid, cx, cy, t, k=4, bank=0):
    sp = assets.player[pid]
    img = sp.get(bank, int(t * 30))
    big = pygame.transform.scale(img, (img.get_width() * k, img.get_height() * k))
    sh = pygame.transform.scale(sp.shadow, (sp.shadow.get_width() * k, sp.shadow.get_height() * k))
    bob = int(math.sin(t * 1.8) * 2)
    s.blit(sh, (cx - sh.get_width() // 2 + 18, cy - sh.get_height() // 2 + 26))
    s.blit(big, (cx - big.get_width() // 2, cy - big.get_height() // 2 + bob))


class HangarScene(Scene):
    music = "hangar"

    def __init__(self, app, sel=None, back_to=None):
        super().__init__(app)
        sv = app.save
        ids = [p["id"] for p in data.PLANES]
        self.sel = ids.index(sel or sv.d["selected"])
        self.hit = ui.Hit()
        self.msg = ""
        self.msg_t = 0.0
        self.back_to = back_to
        self.scroll = 0

    def plane(self):
        return data.PLANES[self.sel]

    def unlocked(self, p):
        return self.app.save.max_mission_done() >= p["unlock"]

    def action(self):
        sv = self.app.save
        p = self.plane()
        if sv.owns(p["id"]):
            sv.d["selected"] = p["id"]
            sv.write()
            audio.play("buy")
            self.say(f"{p['short']} ГОТОВ К ВЫЛЕТУ")
        elif not self.unlocked(p):
            audio.play("deny")
            self.say(f"ОТКРОЕТСЯ ПОСЛЕ МИССИИ {p['unlock']}")
        elif sv.spend(p["price"]):
            sv.d["planes"].append(p["id"])
            sv.d["selected"] = p["id"]
            sv.write()
            audio.play("buy")
            self.say(f"КУПЛЕН {p['short']}!")
        else:
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО МОНЕТ")

    def say(self, m):
        self.msg = m
        self.msg_t = 2.5

    def update(self, dt, inp):
        n = len(data.PLANES)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        if inp.wheel:
            self.sel = (self.sel - inp.wheel) % n
        self.msg_t -= dt
        k = self.hit.at(inp.mouse)
        if inp.click and k is not None:
            if isinstance(k, int):
                self.sel = k
                audio.play("move")
            elif k == "act":
                self.action()
            elif k == "work":
                self.goto_work()
            elif k == "mods":
                self.app.switch(ModulesScene(self.app, self.plane()["id"]))
            elif k == "back":
                self.back()
        if inp.pressed("confirm"):
            self.action()
        if inp.pressed("tab_r") or inp.pressed("right"):
            self.goto_work()
        if inp.pressed("back"):
            self.back()

    def goto_work(self):
        p = self.plane()
        if self.app.save.owns(p["id"]):
            audio.play("click")
            self.app.switch(WorkshopScene(self.app, p["id"]))
        else:
            audio.play("deny")
            self.say("СНАЧАЛА КУПИТЕ САМОЛЁТ")

    def back(self):
        audio.play("click")
        if self.back_to:
            self.app.switch(self.back_to(self.app))
        else:
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 1))

    def draw(self, s):
        sv = self.app.save
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "АНГАР", sv)
        self.hit.clear()
        # --- список самолётов ---
        lr = pygame.Rect(6, 30, 168, H - 52)
        ui.panel(s, lr, "dark")
        rowh = 25
        for i, p in enumerate(data.PLANES):
            r = pygame.Rect(lr.left + 4, lr.top + 4 + i * rowh, lr.width - 8, rowh - 2)
            selp = i == self.sel
            ui.panel(s, r, "sel" if selp else "olive", rivets=False)
            if selp:
                s.fill(ui.YELLOW, (r.left, r.top, 2, r.height))
            sp = assets.player[p["id"]].get(0, 0)
            sm = pygame.transform.scale(sp, (sp.get_width() * 2 // 3, sp.get_height() * 2 // 3))
            s.blit(sm, (r.left + 14 - sm.get_width() // 2, r.centery - sm.get_height() // 2))
            owned = sv.owns(p["id"])
            col = ui.WHITE if owned else (ui.GREY if self.unlocked(p) else ui.DGREY)
            font.FONT.draw(s, p["short"], r.left + 30, r.top + 4, ui.YELLOW if selp else col)
            if p["id"] == sv.d["selected"]:
                font.FONT.draw(s, "В БОЮ", r.right - 4, r.top + 13, ui.GREEN, align="right")
            elif owned:
                font.FONT.draw(s, "ЕСТЬ", r.right - 4, r.top + 13, ui.GREY, align="right")
            elif not self.unlocked(p):
                s.blit(icon("lock"), (r.right - 18, r.top + 3))
            else:
                ui.coins(s, r.right - 4, r.top + 13, p["price"], ui.YELLOW if sv.coins >= p["price"] else ui.RED,
                         align="right")
            font.FONT.draw(s, "★" * 0 + f"T{p['tier']}", r.left + 30, r.top + 13, ui.DGREY)
            self.hit.add(r, i)
        # --- превью ---
        p = self.plane()
        pr = pygame.Rect(180, 30, 250, 200)
        ui.panel(s, pr, "dark")
        # разметка стоянки
        for k in range(-3, 4):
            s.fill((70, 72, 60), (pr.centerx + k * 30, pr.top + 6, 1, pr.height - 12))
        pygame.draw.circle(s, (200, 170, 60), (pr.centerx, pr.centery + 6), 70, 1)
        draw_plane_big(s, p["id"], pr.centerx, pr.centery + 6, self.t, 4)
        if not sv.owns(p["id"]) and not self.unlocked(p):
            ov = pygame.Surface(pr.size, pygame.SRCALPHA)
            ov.fill((0, 0, 0, 120))
            s.blit(ov, pr.topleft)
            s.blit(icon("lock", 3), (pr.centerx - 24, pr.centery - 24))
            font.FONT.draw(s, f"ОТКРОЕТСЯ ПОСЛЕ МИССИИ {p['unlock']}", pr.centerx, pr.bottom - 18, ui.RED,
                           align="center")
        font.BIG.draw(s, p["short"], pr.left + 8, pr.top + 8, ui.YELLOW)
        font.FONT.draw(s, p["nation"].upper(), pr.left + 8, pr.top + 26, ui.GREY)
        font.FONT.draw(s, f"ТИР {p['tier']}", pr.right - 8, pr.top + 8, ui.WHITE, align="right")
        # описание
        dr = pygame.Rect(180, 234, 250, H - 256)
        ui.panel(s, dr, "dark")
        font.FONT.draw(s, p["name"], dr.left + 8, dr.top + 7, ui.WHITE)
        font.FONT.draw_wrapped(s, p["desc"], dr.left + 8, dr.top + 20, dr.width - 16, ui.GREY, gap=9)
        font.FONT.draw(s, "ОСОБЕННОСТЬ: " + p["trait"].upper(), dr.left + 8, dr.bottom - 26, ui.YELLOW)
        font.FONT.draw_wrapped(s, p["trait_desc"], dr.left + 8, dr.bottom - 15, dr.width - 16, ui.WHITE, gap=9)
        # --- характеристики ---
        sr = pygame.Rect(436, 30, W - 442, 200)
        ui.panel(s, sr, "dark")
        font.FONT.draw(s, "ХАРАКТЕРИСТИКИ", sr.left + 8, sr.top + 7, ui.YELLOW)
        lo = Loadout(sv, p["id"]) if sv.owns(p["id"]) else None
        y = sr.top + 22
        for name, base, cur, mx, col in stat_rows(p, lo):
            font.FONT.draw(s, name, sr.left + 8, y, ui.GREY)
            val = f"{int(cur)}" if cur == base else f"{int(base)}+{int(cur - base)}"
            font.FONT.draw(s, val, sr.right - 8, y, ui.WHITE if cur == base else ui.GREEN, align="right")
            ui.bar(s, sr.left + 8, y + 10, sr.width - 16, 5, min(1, cur / mx), shade(col, 0.6))
            ui.bar(s, sr.left + 8, y + 10, sr.width - 16, 5, min(1, base / mx), col)
            if cur > base:
                bw = int((sr.width - 16) * min(1, cur / mx))
                s.fill(shade(col, 1.4), (sr.left + 8 + int((sr.width - 16) * min(1, base / mx)), y + 10,
                                        max(0, bw - int((sr.width - 16) * min(1, base / mx))), 5))
            y += 24
        font.FONT.draw(s, "ОРУЖИЕ:", sr.left + 8, y + 2, ui.GREY)
        font.FONT.draw(s, data.GUN_NAMES[p["gun"]], sr.right - 8, y + 2, ui.WHITE, align="right")
        font.FONT.draw(s, "СПЕЦ:", sr.left + 8, y + 13, ui.GREY)
        font.FONT.draw(s, data.SPECIAL_NAMES[p["special"]], sr.right - 8, y + 13, ui.WHITE, align="right")
        font.FONT.draw(s, "АВИАУДАРЫ:", sr.left + 8, y + 24, ui.GREY)
        font.FONT.draw(s, str(p["strikes"]), sr.right - 8, y + 24, ui.WHITE, align="right")
        # --- кнопки ---
        br = pygame.Rect(436, 236, W - 442, H - 258)
        ui.panel(s, br, "olive")
        owned = sv.owns(p["id"])
        if owned:
            t1 = "В БОЙ НА НЁМ" if p["id"] != sv.d["selected"] else "ВЫБРАН"
            st = "normal" if p["id"] != sv.d["selected"] else "disabled"
        elif self.unlocked(p):
            t1 = f"КУПИТЬ  {fmt_money(p['price'])}"
            st = "active" if sv.coins >= p["price"] else "disabled"
        else:
            t1 = "ЗАКРЫТО"
            st = "disabled"
        for i, (txt, key, stt, ic) in enumerate(((t1, "act", st, "coin" if not owned else "star"),
                                                ("МАСТЕРСКАЯ", "work", "normal" if owned else "disabled", "engine"),
                                                ("МОДУЛИ", "mods", "normal" if owned else "disabled", "sync"),
                                                ("НАЗАД", "back", "normal", None))):
            r = pygame.Rect(br.left + 8, br.top + 8 + i * 24, br.width - 16, 20)
            ui.button(s, r, txt, stt, icon=ic)
            self.hit.add(r, key)
        if self.msg_t > 0:
            ui.panel(s, (184, 206, 242, 20), "red", rivets=False)
            font.FONT.draw(s, self.msg, 305, 212, ui.WHITE, align="center")
        bottom_hint(s, "ВВЕРХ/ВНИЗ - ВЫБОР  ENTER - КУПИТЬ/ВЫБРАТЬ  E - МАСТЕРСКАЯ  ESC - НАЗАД")


class WorkshopScene(Scene):
    music = "hangar"

    def __init__(self, app, plane_id=None):
        super().__init__(app)
        sv = app.save
        self.owned = [p["id"] for p in data.PLANES if sv.owns(p["id"])]
        pid = plane_id or sv.d["selected"]
        self.pi = self.owned.index(pid) if pid in self.owned else 0
        self.sel = 0
        self.hit = ui.Hit()
        self.msg = ""
        self.msg_t = 0
        self.flash = {}

    @property
    def pid(self):
        return self.owned[self.pi]

    def buy(self):
        sv = self.app.save
        p = data.PLANE_BY_ID[self.pid]
        tr = data.TRACKS[self.sel]
        lv = sv.level(self.pid, tr["id"])
        if lv >= tr["max"]:
            audio.play("deny")
            self.say("МАКСИМАЛЬНЫЙ УРОВЕНЬ")
            return
        cost = data.track_cost(tr, p, lv)
        if sv.spend(cost):
            sv.set_level(self.pid, tr["id"], lv + 1)
            sv.write()
            audio.play("buy")
            self.flash[self.sel] = 0.5
            self.say(f"{tr['name'].upper()}: УРОВЕНЬ {lv + 1}")
        else:
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО МОНЕТ")

    def say(self, m):
        self.msg, self.msg_t = m, 2.0

    def update(self, dt, inp):
        n = len(data.TRACKS)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        if inp.pressed("tab_l") or inp.pressed("left"):
            self.pi = (self.pi - 1) % len(self.owned)
            audio.play("click")
        if inp.pressed("tab_r") or inp.pressed("right"):
            self.pi = (self.pi + 1) % len(self.owned)
            audio.play("click")
        self.msg_t -= dt
        for k in list(self.flash):
            self.flash[k] -= dt
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved and isinstance(k, int):
            self.sel = k
        if inp.click and k is not None:
            if isinstance(k, int):
                if self.sel == k:
                    self.buy()
                self.sel = k
            elif k == "buy":
                self.buy()
            elif k == "prev":
                self.pi = (self.pi - 1) % len(self.owned)
            elif k == "next":
                self.pi = (self.pi + 1) % len(self.owned)
            elif k == "back":
                self.back()
        if inp.pressed("confirm"):
            self.buy()
        if inp.pressed("back"):
            self.back()

    def back(self):
        audio.play("click")
        from .menu import MainMenu
        self.app.switch(MainMenu(self.app, 2))

    def draw(self, s):
        sv = self.app.save
        p = data.PLANE_BY_ID[self.pid]
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "МАСТЕРСКАЯ", sv)
        self.hit.clear()
        # переключатель самолёта
        hr = pygame.Rect(6, 30, 300, 26)
        ui.panel(s, hr, "dark", rivets=False)
        ui.button(s, (hr.left + 4, hr.top + 4, 22, 18), "<", "normal")
        ui.button(s, (hr.right - 26, hr.top + 4, 22, 18), ">", "normal")
        self.hit.add((hr.left + 4, hr.top + 4, 22, 18), "prev")
        self.hit.add((hr.right - 26, hr.top + 4, 22, 18), "next")
        font.FONT.draw(s, f"{p['short']}  ({self.pi + 1}/{len(self.owned)})", hr.centerx, hr.top + 9, ui.YELLOW,
                       align="center")
        # ветки улучшений
        rowh = 34
        for i, tr in enumerate(data.TRACKS):
            r = pygame.Rect(6, 60 + i * rowh, 300, rowh - 3)
            selr = i == self.sel
            ui.panel(s, r, "sel" if selr else "olive", rivets=False)
            if self.flash.get(i, 0) > 0:
                ov = pygame.Surface(r.size, pygame.SRCALPHA)
                ov.fill((255, 240, 160, int(160 * self.flash[i] / 0.5)))
                s.blit(ov, r.topleft)
            if selr:
                s.fill(ui.YELLOW, (r.left, r.top, 2, r.height))
            ui.panel(s, (r.left + 4, r.top + 3, 26, 25), "dark", rivets=False)
            s.blit(icon(tr["icon"]), (r.left + 9, r.top + 7))
            lv = sv.level(self.pid, tr["id"])
            font.FONT.draw(s, tr["name"].upper(), r.left + 36, r.top + 5, ui.YELLOW if selr else ui.WHITE)
            ui.pips(s, r.left + 36, r.top + 17, lv, tr["max"], ui.YELLOW, size=6)
            if lv < tr["max"]:
                cost = data.track_cost(tr, p, lv)
                ui.coins(s, r.right - 6, r.top + 5, cost, ui.YELLOW if sv.coins >= cost else ui.RED, align="right")
                font.FONT.draw(s, tr["levels"][lv], r.right - 6, r.top + 17, ui.GREEN, align="right")
            else:
                font.FONT.draw(s, "МАКС.", r.right - 6, r.top + 11, ui.GREEN, align="right")
            self.hit.add(r, i)
        # детали
        tr = data.TRACKS[self.sel]
        lv = sv.level(self.pid, tr["id"])
        dr = pygame.Rect(312, 30, W - 318, 196)
        ui.panel(s, dr, "dark")
        ui.panel(s, (dr.left + 8, dr.top + 8, 44, 44), "olive", rivets=False)
        s.blit(icon(tr["icon"], 2), (dr.left + 14, dr.top + 14))
        font.BIG.draw(s, tr["name"].upper(), dr.left + 60, dr.top + 10, ui.YELLOW)
        font.FONT.draw(s, f"УРОВЕНЬ {lv} / {tr['max']}", dr.left + 60, dr.top + 32, ui.WHITE)
        ui.pips(s, dr.left + 60, dr.top + 43, lv, tr["max"], ui.YELLOW, size=7)
        font.FONT.draw_wrapped(s, tr["desc"], dr.left + 10, dr.top + 60, dr.width - 20, ui.GREY, gap=10)
        y = dr.top + 92
        for i, txt in enumerate(tr["levels"]):
            col = ui.GREEN if i < lv else (ui.YELLOW if i == lv else ui.DGREY)
            mark = "■" if i < lv else ("►" if i == lv else "·")
            font.FONT.draw(s, f"{i + 1}. {txt}", dr.left + 14, y, col)
            if i < lv:
                s.fill(ui.GREEN, (dr.left + 8, y + 2, 3, 3))
            elif i == lv:
                s.fill(ui.YELLOW, (dr.left + 8, y + 2, 3, 3))
            y += 11
        # кнопка покупки
        br = pygame.Rect(312, 230, W - 318, 30)
        if lv < tr["max"]:
            cost = data.track_cost(tr, p, lv)
            st = "active" if sv.coins >= cost else "disabled"
            ui.button(s, br, f"УЛУЧШИТЬ  {fmt_money(cost)}", st, icon="coin")
        else:
            ui.button(s, br, "ВЕТКА ПОЛНОСТЬЮ УЛУЧШЕНА", "disabled")
        self.hit.add(br, "buy")
        # итоговые характеристики
        lo = Loadout(sv, self.pid)
        cr = pygame.Rect(312, 264, W - 318, H - 286)
        ui.panel(s, cr, "dark")
        draw_plane_big(s, self.pid, cr.left + 38, cr.centery, self.t, 2)
        stats = [("Броня", f"{int(lo.max_hp)}"), ("Скорость", f"{int(lo.speed)}"),
                 ("Урон", f"{lo.dmg:.1f}"), ("Темп", f"{lo.rof:.1f}/с"), ("Потоков", f"{lo.streams}"),
                 ("Крит", f"{int(lo.crit * 100)}%"), ("Авиаудары", f"{lo.strikes}"),
                 ("Спец.", f"ур.{lo.special_lv}")]
        for i, (a, b) in enumerate(stats):
            x = cr.left + 80 + (i % 2) * 120
            y = cr.top + 10 + (i // 2) * 12
            font.FONT.draw(s, a, x, y, ui.GREY)
            font.FONT.draw(s, b, x + 110, y, ui.WHITE, align="right")
        if self.msg_t > 0:
            ui.panel(s, (6, H - 38, 300, 18), "red", rivets=False)
            font.FONT.draw(s, self.msg, 156, H - 32, ui.WHITE, align="center")
        bottom_hint(s, "ВВЕРХ/ВНИЗ - ВЕТКА  ENTER - УЛУЧШИТЬ  Q/E - САМОЛЁТ  ESC - НАЗАД")


class ModulesScene(Scene):
    music = "hangar"

    def __init__(self, app, plane_id=None):
        super().__init__(app)
        sv = app.save
        self.owned = [p["id"] for p in data.PLANES if sv.owns(p["id"])]
        pid = plane_id or sv.d["selected"]
        self.pi = self.owned.index(pid) if pid in self.owned else 0
        self.sel = 0
        self.cols = 6
        self.hit = ui.Hit()
        self.msg = ""
        self.msg_t = 0

    @property
    def pid(self):
        return self.owned[self.pi]

    def say(self, m):
        self.msg, self.msg_t = m, 2.0

    def unlocked(self, m):
        return self.app.save.max_mission_done() >= m["unlock"]

    def act(self):
        sv = self.app.save
        m = data.MODULES[self.sel]
        p = data.PLANE_BY_ID[self.pid]
        eq = sv.equipped(self.pid)
        if m["id"] not in sv.d["modules"]:
            if not self.unlocked(m):
                audio.play("deny")
                self.say(f"ОТКРОЕТСЯ ПОСЛЕ МИССИИ {m['unlock']}")
            elif sv.spend(m["price"]):
                sv.d["modules"].append(m["id"])
                if len(eq) < p["slots"]:
                    eq.append(m["id"])
                    sv.set_equipped(self.pid, eq)
                    self.say("КУПЛЕНО И УСТАНОВЛЕНО")
                else:
                    self.say("КУПЛЕНО. НЕТ СВОБОДНЫХ СЛОТОВ")
                sv.write()
                audio.play("buy")
            else:
                audio.play("deny")
                self.say("НЕДОСТАТОЧНО МОНЕТ")
        elif m["id"] in eq:
            eq.remove(m["id"])
            sv.set_equipped(self.pid, eq)
            sv.write()
            audio.play("click")
            self.say("МОДУЛЬ СНЯТ")
        elif len(eq) < p["slots"]:
            eq.append(m["id"])
            sv.set_equipped(self.pid, eq)
            sv.write()
            audio.play("buy")
            self.say("МОДУЛЬ УСТАНОВЛЕН")
        else:
            audio.play("deny")
            self.say("ВСЕ СЛОТЫ ЗАНЯТЫ — СНИМИТЕ МОДУЛЬ")

    def update(self, dt, inp):
        n = len(data.MODULES)
        c = self.cols
        if inp.pressed("left"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("right"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        if inp.pressed("up"):
            self.sel = (self.sel - c) % n
            audio.play("move")
        if inp.pressed("down"):
            self.sel = (self.sel + c) % n if self.sel + c < n else self.sel % c
            audio.play("move")
        if inp.pressed("tab_l"):
            self.pi = (self.pi - 1) % len(self.owned)
            audio.play("click")
        if inp.pressed("tab_r"):
            self.pi = (self.pi + 1) % len(self.owned)
            audio.play("click")
        self.msg_t -= dt
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved and isinstance(k, int):
            self.sel = k
        if inp.click and k is not None:
            if isinstance(k, int):
                if k == self.sel:
                    self.act()
                self.sel = k
            elif k == "act":
                self.act()
            elif k == "prev":
                self.pi = (self.pi - 1) % len(self.owned)
            elif k == "next":
                self.pi = (self.pi + 1) % len(self.owned)
            elif isinstance(k, tuple) and k[0] == "slot":
                self.sel = [m["id"] for m in data.MODULES].index(k[1])
                self.act()
        if inp.pressed("confirm"):
            self.act()
        if inp.pressed("back"):
            audio.play("click")
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 3))

    def draw(self, s):
        sv = self.app.save
        p = data.PLANE_BY_ID[self.pid]
        eq = sv.equipped(self.pid)
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "МОДУЛИ", sv)
        self.hit.clear()
        # сетка модулей по категориям (цвет рамки)
        gr = pygame.Rect(6, 30, 318, 260)
        ui.panel(s, gr, "dark")
        cell = 44
        for i, m in enumerate(data.MODULES):
            cx = gr.left + 10 + (i % self.cols) * 50
            cy = gr.top + 10 + (i // self.cols) * 58
            r = pygame.Rect(cx, cy, cell, cell)
            owned = m["id"] in sv.d["modules"]
            on = m["id"] in eq
            catc = ui.CAT_COL[m["cat"]]
            ui.panel(s, r, "sel" if i == self.sel else "olive", rivets=False)
            s.fill(catc, (r.left + 1, r.top + 1, r.width - 2, 2))
            img = icon(m["icon"], 2)
            if not owned and not self.unlocked(m):
                img = img.copy()
                img.fill((70, 70, 70, 255), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(img, (r.centerx - 16, r.centery - 15))
            if on:
                s.fill(ui.GREEN, (r.right - 9, r.top + 5, 6, 6))
                s.fill(ui.BLACK, (r.right - 10, r.top + 4, 8, 1))
            if not owned:
                if self.unlocked(m):
                    font.FONT.draw(s, fmt_money(m["price"]), r.centerx, r.bottom + 2,
                                   ui.YELLOW if sv.coins >= m["price"] else ui.RED, align="center")
                else:
                    s.blit(icon("lock"), (r.right - 17, r.bottom - 17))
                    font.FONT.draw(s, f"МИС.{m['unlock']}", r.centerx, r.bottom + 2, ui.DGREY, align="center")
            else:
                font.FONT.draw(s, "СТОИТ" if on else "ЕСТЬ", r.centerx, r.bottom + 2,
                               ui.GREEN if on else ui.GREY, align="center")
            if i == self.sel:
                pygame.draw.rect(s, ui.YELLOW, r.inflate(2, 2), 1)
            self.hit.add(r, i)
        # легенда категорий
        lx = gr.left + 8
        for cat in data.MODULE_CATS:
            s.fill(ui.CAT_COL[cat], (lx, gr.bottom - 12, 6, 6))
            font.FONT.draw(s, cat.upper(), lx + 9, gr.bottom - 12, ui.GREY)
            lx += font.FONT.size(cat)[0] + 22
        # слоты самолёта
        sr = pygame.Rect(6, 294, 318, H - 316)
        ui.panel(s, sr, "olive")
        ui.button(s, (sr.left + 6, sr.top + 6, 16, 16), "<", "normal")
        ui.button(s, (sr.left + 94, sr.top + 6, 16, 16), ">", "normal")
        self.hit.add((sr.left + 6, sr.top + 6, 16, 16), "prev")
        self.hit.add((sr.left + 94, sr.top + 6, 16, 16), "next")
        font.FONT.draw(s, p["short"], sr.left + 58, sr.top + 11, ui.YELLOW, align="center")
        font.FONT.draw(s, f"СЛОТЫ {len(eq)}/{p['slots']}", sr.left + 58, sr.top + 26, ui.GREY, align="center")
        for k in range(4):
            r = pygame.Rect(sr.left + 122 + k * 48, sr.top + 6, 42, 32)
            if k < p["slots"]:
                ui.panel(s, r, "dark", rivets=False)
                if k < len(eq):
                    s.blit(icon(data.MODULE_BY_ID[eq[k]]["icon"]), (r.centerx - 8, r.centery - 8))
                    self.hit.add(r, ("slot", eq[k]))
                else:
                    font.FONT.draw(s, "ПУСТО", r.centerx, r.centery - 3, ui.DGREY, align="center")
            else:
                ui.panel(s, r, "red", rivets=False, alpha=None)
                s.blit(icon("lock"), (r.centerx - 8, r.centery - 8))
        # детали модуля
        m = data.MODULES[self.sel]
        dr = pygame.Rect(330, 30, W - 336, 224)
        ui.panel(s, dr, "dark")
        catc = ui.CAT_COL[m["cat"]]
        ui.panel(s, (dr.left + 10, dr.top + 10, 68, 68), "olive", rivets=False)
        s.blit(icon(m["icon"], 4), (dr.left + 12, dr.top + 12))
        font.FONT.draw(s, m["cat"].upper(), dr.left + 88, dr.top + 12, catc)
        lines = font.BIG.wrap(m["name"].upper(), dr.width - 96)
        for i, ln in enumerate(lines[:2]):
            font.BIG.draw(s, ln, dr.left + 88, dr.top + 24 + i * 18, ui.YELLOW)
        font.FONT.draw_wrapped(s, m["desc"], dr.left + 12, dr.top + 90, dr.width - 24, ui.WHITE, gap=11)
        owned = m["id"] in sv.d["modules"]
        y = dr.bottom - 40
        if owned:
            font.FONT.draw(s, "КУПЛЕН. МОЖНО СТАВИТЬ НА ЛЮБОЙ САМОЛЁТ.", dr.left + 12, y, ui.GREEN)
        elif self.unlocked(m):
            font.FONT.draw(s, "ЦЕНА:", dr.left + 12, y, ui.GREY)
            ui.coins(s, dr.left + 60, y, m["price"], ui.YELLOW)
        else:
            font.FONT.draw(s, f"ОТКРОЕТСЯ ПОСЛЕ МИССИИ {m['unlock']}", dr.left + 12, y, ui.RED)
        on = m["id"] in eq
        if not owned:
            txt, st = (f"КУПИТЬ {fmt_money(m['price'])}", "active" if sv.coins >= m["price"] and self.unlocked(m)
                       else "disabled")
        elif on:
            txt, st = "СНЯТЬ С САМОЛЁТА", "normal"
        else:
            txt, st = "УСТАНОВИТЬ", "active" if len(eq) < p["slots"] else "disabled"
        br = pygame.Rect(dr.left + 10, dr.bottom - 26, dr.width - 20, 20)
        ui.button(s, br, txt, st)
        self.hit.add(br, "act")
        # сводка по владению
        cr = pygame.Rect(330, 258, W - 336, H - 280)
        ui.panel(s, cr, "dark")
        own_n = len(sv.d["modules"])
        font.FONT.draw(s, f"КОЛЛЕКЦИЯ МОДУЛЕЙ: {own_n}/{len(data.MODULES)}", cr.left + 10, cr.top + 10, ui.WHITE)
        ui.bar(s, cr.left + 10, cr.top + 22, cr.width - 20, 5, own_n / len(data.MODULES), ui.YELLOW,
               segments=len(data.MODULES))
        font.FONT.draw_wrapped(s, "Модули покупаются один раз и ставятся в слоты любого самолёта. "
                                  "Число слотов зависит от модели.", cr.left + 10, cr.top + 34, cr.width - 20,
                               ui.GREY, gap=10)
        if self.msg_t > 0:
            ui.panel(s, (330, H - 40, W - 336, 18), "red", rivets=False)
            font.FONT.draw(s, self.msg, 330 + (W - 336) // 2, H - 34, ui.WHITE, align="center")
        bottom_hint(s, "СТРЕЛКИ - ВЫБОР  ENTER - КУПИТЬ/УСТАНОВИТЬ/СНЯТЬ  Q/E - САМОЛЁТ  ESC - НАЗАД")
