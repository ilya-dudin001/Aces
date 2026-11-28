"""Оснащение: 9 слотов категорий, детали с редкостью и уровнями."""
import pygame

from ..app import Scene
from .. import ui, font, audio, data, parts_data as PD
from ..config import W, H
from ..util import fmt_money, shade
from .common import top_bar, bottom_hint
from .hangar import hangar_bg, draw_plane_big
from ..icons_proxy import get as icon
from ..game.loadout import Loadout
from .. import sandbox as SB


def rarity_frame(s, r, rar, sel=False):
    col = PD.RARITY[rar]["col"]
    pygame.draw.rect(s, col, r, 1)
    if sel:
        pygame.draw.rect(s, ui.YELLOW, pygame.Rect(r).inflate(2, 2), 1)


class EquipmentScene(Scene):
    music = "hangar"

    def __init__(self, app, plane_id=None, back_to=None):
        super().__init__(app)
        sv = app.save
        self.owned = [p["id"] for p in data.PLANES if sv.owns(p["id"])]
        pid = plane_id or sv.d["selected"]
        self.pi = self.owned.index(pid) if pid in self.owned else 0
        self.cat = 0
        self.sel = 0
        self.focus = 0  # 0 — категории, 1 — детали
        self.hit = ui.Hit()
        self.msg = ""
        self.msg_t = 0
        self.flash = 0
        self.back_to = back_to

    @property
    def pid(self):
        return self.owned[self.pi]

    def parts(self):
        cid = PD.CATEGORIES[self.cat]["id"]
        lst = [p for p in PD.PARTS if p["cat"] == cid]
        return sorted(lst, key=lambda p: (PD.RARITY_ORDER.index(p["rarity"]), p["price"]))

    def part(self):
        lst = self.parts()
        self.sel = min(self.sel, len(lst) - 1)
        return lst[self.sel]

    def say(self, m):
        self.msg, self.msg_t = m, 2.2

    def available(self, part):
        sv = self.app.save
        return sv.owns_part(part["id"]) or SB.part_for_sale(sv, part)

    def price(self, part):
        return SB.part_price(self.app.save, part)

    def act(self, what=None):
        sv = self.app.save
        part = self.part()
        cat = part["cat"]
        eq = sv.equipment(self.pid)
        owned = sv.owns_part(part["id"])
        lv = sv.part_level(part["id"])
        if what is None:
            what = "buy" if not owned else ("up" if eq.get(cat) == part["id"] else "equip")
        if what == "buy":
            if owned:
                return
            if self.price(part) == 0:
                audio.play("deny")
                self.say("ТОЛЬКО ИЗ ТРОФЕЙНЫХ ЯЩИКОВ И ЗА ДОСТИЖЕНИЯ")
                return
            if not self.available(part):
                audio.play("deny")
                self.say(f"ОТКРОЕТСЯ ПОСЛЕ {part['unlock']} ПРОЙДЕННЫХ МИССИЙ")
                return
            if not sv.spend(self.price(part)):
                audio.play("deny")
                self.say("НЕДОСТАТОЧНО МОНЕТ")
                return
            sv.give_part(part["id"])
            sv.set_part(self.pid, cat, part["id"])
            from ..progress import check_achievements
            got = check_achievements(sv)
            sv.write()
            audio.play("buy")
            self.flash = 0.5
            self.say("КУПЛЕНО И УСТАНОВЛЕНО" + (f" · ДОСТИЖЕНИЕ: {got[0][0]['name'].upper()}" if got else ""))
        elif what == "equip":
            if not owned:
                return self.act("buy")
            if eq.get(cat) == part["id"]:
                if cat in PD.STARTER:
                    return
                sv.set_part(self.pid, cat, None)
                sv.write()
                audio.play("click")
                self.say("ДЕТАЛЬ СНЯТА")
                return
            sv.set_part(self.pid, cat, part["id"])
            sv.write()
            audio.play("buy")
            self.say("УСТАНОВЛЕНО")
        elif what == "up":
            if not owned:
                return self.act("buy")
            if lv >= PD.max_level(part):
                audio.play("deny")
                self.say("МАКСИМАЛЬНЫЙ УРОВЕНЬ")
                return
            cost = PD.upgrade_cost(part, lv)
            if not sv.spend(cost):
                audio.play("deny")
                self.say("НЕДОСТАТОЧНО МОНЕТ")
                return
            sv.d["parts"][part["id"]] = lv + 1
            sv.write()
            audio.play("buy")
            self.flash = 0.5
            self.say(f"{part['name'].upper()}: УРОВЕНЬ {lv + 1}")

    def update(self, dt, inp):
        nc = len(PD.CATEGORIES)
        if self.focus == 0:
            if inp.pressed("up"):
                self.cat = (self.cat - 1) % nc
                self.sel = 0
                audio.play("move")
            if inp.pressed("down"):
                self.cat = (self.cat + 1) % nc
                self.sel = 0
                audio.play("move")
            if inp.pressed("right") or inp.pressed("confirm"):
                self.focus = 1
                eq = self.app.save.equipment(self.pid)
                ids = [p["id"] for p in self.parts()]
                cur = eq.get(PD.CATEGORIES[self.cat]["id"])
                self.sel = ids.index(cur) if cur in ids else 0
                audio.play("click")
            elif inp.pressed("back"):
                self.back()
        else:
            n = len(self.parts())
            if inp.pressed("up"):
                self.sel = (self.sel - 1) % n
                audio.play("move")
            if inp.pressed("down"):
                self.sel = (self.sel + 1) % n
                audio.play("move")
            if inp.pressed("left") or inp.pressed("back"):
                self.focus = 0
                audio.play("click")
            elif inp.pressed("confirm"):
                self.act()
        if inp.pressed("tab_l"):
            self.pi = (self.pi - 1) % len(self.owned)
            audio.play("click")
        if inp.pressed("tab_r"):
            self.pi = (self.pi + 1) % len(self.owned)
            audio.play("click")
        self.msg_t -= dt
        self.flash = max(0, self.flash - dt)
        k = self.hit.at(inp.mouse)
        if inp.click and k is not None:
            if isinstance(k, tuple) and k[0] == "cat":
                self.cat, self.sel, self.focus = k[1], 0, 1
                eq = self.app.save.equipment(self.pid)
                ids = [p["id"] for p in self.parts()]
                cur = eq.get(PD.CATEGORIES[self.cat]["id"])
                self.sel = ids.index(cur) if cur in ids else 0
                audio.play("click")
            elif isinstance(k, tuple) and k[0] == "part":
                self.focus = 1
                if self.sel == k[1]:
                    self.act()
                self.sel = k[1]
                audio.play("move")
            elif k in ("buy", "equip", "up"):
                self.act(k)
            elif k == "prev":
                self.pi = (self.pi - 1) % len(self.owned)
            elif k == "next":
                self.pi = (self.pi + 1) % len(self.owned)
            elif k == "back":
                self.back()

    def back(self):
        audio.play("click")
        if self.back_to:
            self.app.switch(self.back_to(self.app))
        else:
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 3))

    def draw(self, s):
        sv = self.app.save
        p = data.PLANE_BY_ID[self.pid]
        eq = sv.equipment(self.pid)
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "ОСНАЩЕНИЕ", sv)
        self.hit.clear()
        # переключатель самолёта
        hr = pygame.Rect(6, 28, 186, 22)
        ui.panel(s, hr, "dark", rivets=False)
        for key, rx, t in (("prev", hr.left + 3, "<"), ("next", hr.right - 21, ">")):
            ui.button(s, (rx, hr.top + 3, 18, 16), t, "normal")
            self.hit.add((rx, hr.top + 3, 18, 16), key)
        font.FONT.draw(s, p["short"], hr.centerx, hr.top + 8, ui.YELLOW, align="center")
        # слоты категорий
        for i, c in enumerate(PD.CATEGORIES):
            r = pygame.Rect(6, 53 + i * 31, 186, 29)
            sel = i == self.cat
            ui.panel(s, r, "sel" if sel else "olive", rivets=False)
            if sel:
                s.fill(ui.YELLOW if self.focus == 0 else ui.GREY, (r.left, r.top, 2, r.height))
            pid = eq.get(c["id"])
            box = pygame.Rect(r.left + 4, r.top + 3, 23, 23)
            ui.panel(s, box, "dark", rivets=False)
            if pid:
                part = PD.PART_BY_ID[pid]
                s.blit(icon(part["icon"]), (box.left + 3, box.top + 3))
                rarity_frame(s, box, part["rarity"])
                font.FONT.draw(s, c["name"].upper(), r.left + 32, r.top + 4, ui.GREY)
                font.FONT.draw(s, part["name"][:24], r.left + 32, r.top + 15, PD.RARITY[part["rarity"]]["col"])
                ui.pips(s, r.right - 4 - 5 * PD.max_level(part), r.top + 5, sv.part_level(pid),
                        PD.max_level(part), ui.YELLOW, size=3)
            else:
                s.blit(icon(c["icon"]), (box.left + 3, box.top + 3))
                font.FONT.draw(s, c["name"].upper(), r.left + 32, r.top + 4, ui.GREY)
                font.FONT.draw(s, "ПУСТО", r.left + 32, r.top + 15, ui.DGREY)
            self.hit.add(r, ("cat", i))
        # детали категории
        cat = PD.CATEGORIES[self.cat]
        lr = pygame.Rect(198, 28, 206, H - 50)
        ui.panel(s, lr, "dark")
        font.FONT.draw(s, cat["name"].upper(), lr.left + 8, lr.top + 7, ui.YELLOW)
        font.FONT.draw_wrapped(s, cat["desc"], lr.left + 8, lr.top + 18, lr.width - 16, ui.GREY, gap=9)
        parts = self.parts()
        for i, part in enumerate(parts):
            r = pygame.Rect(lr.left + 5, lr.top + 40 + i * 37, lr.width - 10, 34)
            sel = i == self.sel and self.focus == 1
            owned = sv.owns_part(part["id"])
            avail = self.available(part)
            ui.panel(s, r, "sel" if sel else ("olive" if owned else "dark"), rivets=False)
            rc = PD.RARITY[part["rarity"]]["col"]
            s.fill(rc, (r.left + 1, r.top + 1, 3, r.height - 2))
            box = pygame.Rect(r.left + 7, r.top + 5, 24, 24)
            ui.panel(s, box, "dark", rivets=False)
            img = icon(part["icon"])
            if not owned and not avail:
                img = img.copy()
                img.fill((80, 80, 80, 255), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(img, (box.left + 4, box.top + 4))
            rarity_frame(s, box, part["rarity"])
            font.FONT.draw(s, part["name"][:26], r.left + 36, r.top + 5, ui.YELLOW if sel else ui.WHITE)
            if owned:
                lv = sv.part_level(part["id"])
                ui.pips(s, r.left + 36, r.top + 17, lv, PD.max_level(part), rc, size=5)
                if eq.get(part["cat"]) == part["id"]:
                    font.FONT.draw(s, "СТОИТ", r.right - 6, r.top + 18, ui.GREEN, align="right")
            elif self.price(part) == 0:
                font.FONT.draw(s, "ТРОФЕЙ", r.left + 36, r.top + 18, rc)
            elif avail:
                pr = self.price(part)
                ui.coins(s, r.left + 40, r.top + 18, pr, ui.YELLOW if sv.coins >= pr else ui.RED)
            else:
                s.blit(icon("lock"), (r.right - 18, r.top + 14))
                font.FONT.draw(s, f"МИССИЙ: {part['unlock']}", r.left + 36, r.top + 18, ui.DGREY)
            if sel and self.flash > 0:
                ov = pygame.Surface(r.size, pygame.SRCALPHA)
                ov.fill((255, 240, 160, int(150 * self.flash / 0.5)))
                s.blit(ov, r.topleft)
            self.hit.add(r, ("part", i))
        # описание детали
        part = self.part()
        dr = pygame.Rect(410, 28, W - 416, 214)
        ui.panel(s, dr, "dark")
        rc = PD.RARITY[part["rarity"]]["col"]
        box = pygame.Rect(dr.left + 8, dr.top + 8, 52, 52)
        ui.panel(s, box, "olive", rivets=False)
        s.blit(icon(part["icon"], 3), (box.left + 2, box.top + 2))
        rarity_frame(s, box, part["rarity"])
        font.FONT.draw(s, PD.RARITY[part["rarity"]]["name"].upper(), dr.left + 68, dr.top + 9, rc)
        lines = font.FONT.wrap(part["name"].upper(), dr.width - 76)
        for i, ln in enumerate(lines[:2]):
            font.FONT.draw(s, ln, dr.left + 68, dr.top + 21 + i * 10, ui.YELLOW)
        owned = sv.owns_part(part["id"])
        lv = sv.part_level(part["id"])
        mx = PD.max_level(part)
        font.FONT.draw(s, f"УРОВЕНЬ {lv}/{mx}", dr.left + 68, dr.top + 46, ui.WHITE)
        y = dr.top + 66
        cur = PD.describe(part, max(1, lv))
        font.FONT.draw(s, "СЕЙЧАС:" if owned else "НА 1 УРОВНЕ:", dr.left + 8, y, ui.GREY)
        y += 10
        for ln in cur:
            y += font.FONT.draw_wrapped(s, "· " + ln, dr.left + 10, y, dr.width - 18, ui.WHITE, gap=9)
        if owned and lv < mx:
            y += 3
            font.FONT.draw(s, f"НА {lv + 1} УРОВНЕ:", dr.left + 8, y, ui.GREY)
            y += 10
            nxt = PD.describe(part, lv + 1)
            for a, b in zip(nxt, cur):
                if a != b:
                    y += font.FONT.draw_wrapped(s, "· " + a, dr.left + 10, y, dr.width - 18, ui.GREEN, gap=9)
        # кнопки
        br = pygame.Rect(410, 246, W - 416, H - 268)
        ui.panel(s, br, "olive")
        bw = br.width - 12
        if not owned:
            if self.price(part) == 0:
                ui.button(s, (br.left + 6, br.top + 6, bw, 20), "ТРОФЕЙНАЯ ДЕТАЛЬ", "disabled")
            else:
                ok = self.available(part) and sv.coins >= self.price(part)
                ui.button(s, (br.left + 6, br.top + 6, bw, 20), f"КУПИТЬ {fmt_money(self.price(part))}",
                          "active" if ok else "disabled", icon="coin")
                self.hit.add((br.left + 6, br.top + 6, bw, 20), "buy")
        else:
            on = eq.get(part["cat"]) == part["id"]
            txt = ("СНЯТЬ" if part["cat"] not in PD.STARTER else "УСТАНОВЛЕНО") if on else "УСТАНОВИТЬ"
            ui.button(s, (br.left + 6, br.top + 6, bw, 20), txt, "normal" if not on else "disabled")
            self.hit.add((br.left + 6, br.top + 6, bw, 20), "equip")
            if lv < mx:
                cost = PD.upgrade_cost(part, lv)
                ui.button(s, (br.left + 6, br.top + 30, bw, 20), f"УЛУЧШИТЬ {fmt_money(cost)}",
                          "active" if sv.coins >= cost else "disabled", icon="coin")
                self.hit.add((br.left + 6, br.top + 30, bw, 20), "up")
            else:
                ui.button(s, (br.left + 6, br.top + 30, bw, 20), "МАКСИМАЛЬНЫЙ УРОВЕНЬ", "disabled")
        lo = Loadout(sv, self.pid)
        stats = [("Броня", int(lo.max_hp)), ("Скорость", int(lo.speed)), ("Урон", round(lo.dmg, 1)),
                 ("Темп", round(lo.rof, 1)), ("Крит", f"{int(lo.crit * 100)}%"), ("Уклон", f"{int(lo.dodge * 100)}%")]
        for i, (a, b) in enumerate(stats):
            x = br.left + 8 + (i % 2) * (bw // 2 + 2)
            yy = br.top + 58 + (i // 2) * 11
            font.FONT.draw(s, a, x, yy, ui.GREY)
            font.FONT.draw(s, str(b), x + bw // 2 - 8, yy, ui.WHITE, align="right")
        if self.msg_t > 0:
            ui.panel(s, (198, H - 40, 206, 18), "red", rivets=False)
            font.FONT.draw(s, self.msg[:34], 301, H - 34, ui.WHITE, align="center")
        bottom_hint(s, "ВВЕРХ/ВНИЗ - ВЫБОР  ВПРАВО/ENTER - ДЕТАЛИ  ENTER - КУПИТЬ/СТАВИТЬ/УЛУЧШИТЬ  Q/E - САМОЛЁТ")
