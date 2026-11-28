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
    maxv = dict(hp=220, speed=180, fire=230, rof=15, agi=1.4)
    fire = p["dmg"] * p["rof"]
    rows = [("Броня", p["hp"], lo.max_hp if lo else p["hp"], maxv["hp"], ui.GREEN),
            ("Скорость", p["speed"], lo.speed if lo else p["speed"], maxv["speed"], ui.BLUE),
            ("Огневая мощь", fire, lo.dmg * lo.rof if lo else fire, maxv["fire"], ui.RED),
            ("Скорострельность", p["rof"], lo.rof if lo else p["rof"], maxv["rof"], ui.ORANGE),
            ("Манёвренность", p["agility"] * 100, (lo.accel / lo.speed / 5 * 100) if lo else p["agility"] * 100,
             maxv["agi"] * 100, ui.YELLOW)]
    return rows


def draw_plane_big(s, pid, cx, cy, t, k=4, bank=0, skin=None):
    # уровень детализации ×k: самолёт перерисовывается крупно, а не растягивается
    sp = assets.plane_lod(pid, skin, k)
    big = sp.get(0, int(t * 30))
    sh = sp.shadow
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
        return self.app.save.d.get("sandbox") or self.app.save.missions_done() >= p["unlock"]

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
            self.say(f"НУЖНО ПРОЙТИ МИССИЙ: {p['unlock']}")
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
                self.goto(EquipmentSceneRef, "СНАЧАЛА КУПИТЕ САМОЛЁТ")
            elif k == "skin":
                self.goto(SkinsScene, "СНАЧАЛА КУПИТЕ САМОЛЁТ")
            elif k == "back":
                self.back()
        if inp.pressed("confirm"):
            self.action()
        if inp.pressed("tab_r") or inp.pressed("right"):
            self.goto_work()
        if inp.pressed("back"):
            self.back()
        if inp.pressed("alt"):
            self.goto(SkinsScene, "СНАЧАЛА КУПИТЕ САМОЛЁТ")

    def goto_work(self):
        p = self.plane()
        if self.app.save.owns(p["id"]):
            audio.play("click")
            self.app.switch(WorkshopScene(self.app, p["id"]))
        else:
            audio.play("deny")
            self.say("СНАЧАЛА КУПИТЕ САМОЛЁТ")

    def goto(self, cls, err):
        p = self.plane()
        if self.app.save.owns(p["id"]):
            audio.play("click")
            back = self.back_to
            pid = p["id"]
            self.app.switch(cls(self.app, pid, back_to=lambda app: HangarScene(app, pid, back)))
        else:
            audio.play("deny")
            self.say(err)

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
            sp = assets.plane_lod(p["id"], None, 1).get(0, 0)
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
        draw_plane_big(s, p["id"], pr.centerx, pr.centery + 6, self.t, 4, skin=sv.skin_of(p["id"]))
        if not sv.owns(p["id"]) and not self.unlocked(p):
            ov = pygame.Surface(pr.size, pygame.SRCALPHA)
            ov.fill((0, 0, 0, 120))
            s.blit(ov, pr.topleft)
            s.blit(icon("lock", 3), (pr.centerx - 24, pr.centery - 24))
            font.FONT.draw(s, f"ПРОЙДИТЕ МИССИЙ: {sv.missions_done()}/{p['unlock']}", pr.centerx, pr.bottom - 18,
                           ui.RED, align="center")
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
        font.FONT.draw(s, "ОКРАСОК:", sr.left + 8, y + 35, ui.GREY)
        from .. import skins_data
        sk = skins_data.skins_for(p["id"])
        font.FONT.draw(s, f"{sum(1 for k in sk if sv.skin_owned(p['id'], k['id']))}/{len(sk)}", sr.right - 8, y + 35,
                       ui.WHITE, align="right")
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
                                                ("ОСНАЩЕНИЕ", "mods", "normal" if owned else "disabled", "gear"),
                                                ("ОКРАСКА", "skin", "normal" if owned else "disabled", "paint"),
                                                ("НАЗАД", "back", "normal", None))):
            r = pygame.Rect(br.left + 6, br.top + 5 + i * 19, br.width - 12, 17)
            ui.button(s, r, txt, stt, icon=ic)
            self.hit.add(r, key)
        if self.msg_t > 0:
            ui.panel(s, (184, 206, 242, 20), "red", rivets=False)
            font.FONT.draw(s, self.msg, 305, 212, ui.WHITE, align="center")
        bottom_hint(s, "ВВЕРХ/ВНИЗ - ВЫБОР  ENTER - КУПИТЬ/ВЫБРАТЬ  E - МАСТЕРСКАЯ  TAB - ОКРАСКА  ESC - НАЗАД")


class WorkshopScene(Scene):
    music = "hangar"

    def __init__(self, app, plane_id=None, back_to=None):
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
        draw_plane_big(s, self.pid, cr.left + 38, cr.centery, self.t, 2, skin=sv.skin_of(self.pid))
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


class EquipmentSceneRef:
    """Ленивая ссылка на экран оснащения (избегаем циклического импорта)."""

    def __new__(cls, app, pid, back_to=None):
        from .equipment import EquipmentScene
        return EquipmentScene(app, pid, back_to=back_to)


class SkinsScene(Scene):
    music = "hangar"

    def __init__(self, app, plane_id, back_to=None):
        super().__init__(app)
        from .. import skins_data
        self.pid = plane_id
        self.skins = skins_data.skins_for(plane_id)
        cur = app.save.skin_of(plane_id)
        ids = [k["id"] for k in self.skins]
        self.sel = ids.index(cur) if cur in ids else 0
        self.hit = ui.Hit()
        self.back_to = back_to
        self.msg = ""
        self.msg_t = 0

    def unlock(self, sk):
        """Условие открытия; в песочнице любая окраска продаётся за монеты."""
        from .. import sandbox as SB
        if SB.active(self.app.save):
            return ("coins", SB.skin_price(sk))
        return sk["unlock"]

    def cond(self, sk):
        """(выполнено, текст условия)."""
        from .. import campaign_data as C, pilot_data
        sv = self.app.save
        kind = self.unlock(sk)[0]
        if kind == "coins":
            return True, f"Цена: {fmt_money(self.unlock(sk)[1])}" if self.unlock(sk)[1] else "Доступна"
        if kind == "stars":
            _, cid, need = self.unlock(sk)
            have = C.chapter_stars(sv, cid)
            return have >= need, f"Звёзд в главе {cid}: {min(have, need)}/{need}"
        if kind == "ach":
            a = pilot_data.ACH_BY_ID[self.unlock(sk)[1]]
            return a["id"] in sv.d["ach"], f"Достижение «{a['name']}»: {a['desc']}"
        return False, ""

    def act(self):
        sv = self.app.save
        sk = self.skins[self.sel]
        key = f"{self.pid}:{sk['id']}"
        if sv.skin_owned(self.pid, sk["id"]):
            sv.d["skin_sel"][self.pid] = sk["id"]
            sv.write()
            audio.play("buy")
            self.msg, self.msg_t = "ОКРАСКА ВЫБРАНА", 2
            return
        ok, _ = self.cond(sk)
        if self.unlock(sk)[0] == "coins":
            if sv.spend(self.unlock(sk)[1]):
                sv.give_skin(key)
                sv.d["skin_sel"][self.pid] = sk["id"]
                sv.write()
                audio.play("buy")
                self.msg, self.msg_t = "КУПЛЕНО!", 2
            else:
                audio.play("deny")
                self.msg, self.msg_t = "НЕДОСТАТОЧНО МОНЕТ", 2
        elif ok:
            sv.give_skin(key)
            sv.d["skin_sel"][self.pid] = sk["id"]
            sv.write()
            audio.play("buy")
            self.msg, self.msg_t = "ОКРАСКА ПОЛУЧЕНА!", 2
        else:
            audio.play("deny")
            self.msg, self.msg_t = "УСЛОВИЕ НЕ ВЫПОЛНЕНО", 2

    def update(self, dt, inp):
        n = len(self.skins)
        if inp.pressed("up") or inp.pressed("left"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("down") or inp.pressed("right"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        self.msg_t -= dt
        k = self.hit.at(inp.mouse)
        if inp.click and k is not None:
            if isinstance(k, int):
                if k == self.sel:
                    self.act()
                self.sel = k
            elif k == "act":
                self.act()
            elif k == "back":
                self.back()
        if inp.pressed("confirm"):
            self.act()
        if inp.pressed("back"):
            self.back()

    def back(self):
        audio.play("click")
        if self.back_to:
            self.app.switch(self.back_to(self.app))
        else:
            self.app.switch(HangarScene(self.app, self.pid))

    def draw(self, s):
        sv = self.app.save
        p = data.PLANE_BY_ID[self.pid]
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "ОКРАСКА: " + p["short"], sv)
        self.hit.clear()
        lr = pygame.Rect(6, 30, 180, H - 52)
        ui.panel(s, lr, "dark")
        for i, sk in enumerate(self.skins):
            r = pygame.Rect(lr.left + 4, lr.top + 4 + i * 44, lr.width - 8, 41)
            sel = i == self.sel
            ui.panel(s, r, "sel" if sel else "olive", rivets=False)
            if sel:
                s.fill(ui.YELLOW, (r.left, r.top, 2, r.height))
            img = assets.plane_lod(self.pid, sk["id"], 1).get(0, 0)
            s.blit(img, (r.left + 20 - img.get_width() // 2, r.centery - img.get_height() // 2))
            owned = sv.skin_owned(self.pid, sk["id"])
            font.FONT.draw(s, sk["name"][:22], r.left + 42, r.top + 8, ui.YELLOW if sel else ui.WHITE)
            if sv.skin_of(self.pid) == sk["id"]:
                st, col = "ВЫБРАНА", ui.GREEN
            elif owned:
                st, col = "ЕСТЬ", ui.GREY
            elif self.unlock(sk)[0] == "coins":
                st, col = fmt_money(self.unlock(sk)[1]), ui.YELLOW
            elif self.cond(sk)[0]:
                st, col = "ЗАБРАТЬ!", ui.GREEN
            else:
                st, col = ("ЗА ЗВЁЗДЫ" if self.unlock(sk)[0] == "stars" else "ДОСТИЖЕНИЕ"), ui.DGREY
            font.FONT.draw(s, st, r.left + 42, r.top + 22, col)
            self.hit.add(r, i)
        sk = self.skins[self.sel]
        pr = pygame.Rect(192, 30, 280, 220)
        ui.panel(s, pr, "dark")
        for k in range(-4, 5):
            s.fill((70, 72, 60), (pr.centerx + k * 30, pr.top + 6, 1, pr.height - 12))
        pygame.draw.circle(s, (200, 170, 60), (pr.centerx, pr.centery + 6), 80, 1)
        draw_plane_big(s, self.pid, pr.centerx, pr.centery + 6, self.t, 5, skin=sk["id"])
        dr = pygame.Rect(478, 30, W - 484, 220)
        ui.panel(s, dr, "dark")
        y = dr.top + 8
        for ln in font.BIG.wrap(sk["name"].upper(), dr.width - 16)[:3]:
            font.BIG.draw(s, ln, dr.left + 8, y, ui.YELLOW)
            y += 17
        y += 4
        y += font.FONT.draw_wrapped(s, sk["desc"], dr.left + 8, y, dr.width - 16, ui.WHITE, gap=10) + 8
        ok, txt = self.cond(sk)
        font.FONT.draw(s, "КАК ПОЛУЧИТЬ:", dr.left + 8, y, ui.GREY)
        y += 11
        font.FONT.draw_wrapped(s, txt, dr.left + 8, y, dr.width - 16, ui.GREEN if ok else ui.ORANGE, gap=10)
        br = pygame.Rect(192, 256, W - 198, H - 278)
        ui.panel(s, br, "olive")
        owned = sv.skin_owned(self.pid, sk["id"])
        if owned:
            txt, st = ("ВЫБРАНА" if sv.skin_of(self.pid) == sk["id"] else "ВЫБРАТЬ"), "normal"
        elif self.unlock(sk)[0] == "coins":
            txt, st = f"КУПИТЬ {fmt_money(self.unlock(sk)[1])}", "active" if sv.coins >= self.unlock(sk)[1] else "disabled"
        else:
            txt, st = ("ПОЛУЧИТЬ" if ok else "НЕДОСТУПНО"), ("active" if ok else "disabled")
        r = pygame.Rect(br.left + 8, br.top + 10, br.width // 2 - 12, 24)
        ui.button(s, r, txt, st, icon="paint")
        self.hit.add(r, "act")
        r2 = pygame.Rect(br.centerx + 4, br.top + 10, br.width // 2 - 12, 24)
        ui.button(s, r2, "НАЗАД", "normal")
        self.hit.add(r2, "back")
        font.FONT.draw_wrapped(s, "Окраски — исторические ливреи асов и камуфляжи театров. Часть покупается, часть "
                                  "выдаётся за звёзды глав и достижения.", br.left + 8, br.top + 44, br.width - 16,
                               ui.GREY, gap=10)
        if self.msg_t > 0:
            ui.panel(s, (192, 226, 280, 20), "red", rivets=False)
            font.FONT.draw(s, self.msg, 332, 232, ui.WHITE, align="center")
        bottom_hint(s, "СТРЕЛКИ - ВЫБОР  ENTER - КУПИТЬ/ВЫБРАТЬ  ESC - НАЗАД")
