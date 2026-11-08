"""Пилот: уровень, дерево навыков и достижения."""
import pygame

from ..app import Scene
from .. import ui, font, audio, pilot_data as PD, progress
from ..config import W, H
from ..util import shade
from .common import top_bar, bottom_hint, backdrop, dim
from ..icons_proxy import get as icon


def reward_text(rw):
    from .. import parts_data, skins_data
    kind, val = rw
    if kind == "coins":
        return f"{val} монет"
    if kind == "skin":
        pid, sid = val.split(":")
        return "Окраска «" + skins_data.skin(pid, sid)["name"] + "»"
    p = parts_data.PART_BY_ID[val]
    return parts_data.RARITY[p["rarity"]]["name"] + ": " + p["name"]


class PilotScene(Scene):
    music = "hangar"

    def __init__(self, app, tab=0):
        super().__init__(app)
        self.tab = tab
        self.col = 0
        self.row = 0
        self.hit = ui.Hit()
        self.msg = ""
        self.msg_t = 0
        self.flash = {}

    def perk_at(self, col, row):
        b = PD.BRANCHES[col]["id"]
        for p in PD.PERKS:
            if p["branch"] == b and p["row"] == row:
                return p

    def can_invest(self, p):
        sv = self.app.save
        r = sv.perk_rank(p["id"])
        if r >= len(p["ranks"]):
            return False, "МАКСИМАЛЬНЫЙ РАНГ"
        if sv.branch_points(p["branch"]) < PD.row_requirement(p["row"]):
            return False, f"НУЖНО {PD.row_requirement(p['row'])} ОЧК. В ВЕТКЕ"
        if sv.perk_points() <= 0:
            return False, "НЕТ СВОБОДНЫХ ОЧКОВ"
        return True, ""

    def invest(self):
        sv = self.app.save
        p = self.perk_at(self.col, self.row)
        ok, why = self.can_invest(p)
        if not ok:
            audio.play("deny")
            self.msg, self.msg_t = why, 2
            return
        sv.d["pilot"]["perks"][p["id"]] = sv.perk_rank(p["id"]) + 1
        sv.write()
        audio.play("buy")
        self.flash[p["id"]] = 0.5
        self.msg, self.msg_t = f"{p['name'].upper()}: РАНГ {sv.perk_rank(p['id'])}", 2

    def reset(self):
        sv = self.app.save
        spent = sum(sv.d["pilot"]["perks"].values())
        cost = 500 * spent
        if spent == 0:
            return
        if not sv.spend(cost):
            audio.play("deny")
            self.msg, self.msg_t = f"СБРОС СТОИТ {cost}", 2
            return
        sv.d["pilot"]["perks"] = {}
        sv.write()
        audio.play("boom")
        self.msg, self.msg_t = "НАВЫКИ СБРОШЕНЫ", 2

    def update(self, dt, inp):
        if inp.pressed("tab_l") or inp.pressed("tab_r") or inp.pressed("alt"):
            self.tab ^= 1
            audio.play("click")
        self.msg_t -= dt
        for k in list(self.flash):
            self.flash[k] -= dt
        if self.tab == 0:
            if inp.pressed("left"):
                self.col = (self.col - 1) % 3
                audio.play("move")
            if inp.pressed("right"):
                self.col = (self.col + 1) % 3
                audio.play("move")
            if inp.pressed("up"):
                self.row = (self.row - 1) % 6
                audio.play("move")
            if inp.pressed("down"):
                self.row = (self.row + 1) % 6
                audio.play("move")
            if inp.pressed("confirm"):
                self.invest()
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved and isinstance(k, tuple) and k[0] == "perk":
            self.col, self.row = k[1], k[2]
        if inp.click and k is not None:
            if isinstance(k, tuple) and k[0] == "perk":
                if (self.col, self.row) == (k[1], k[2]):
                    self.invest()
                self.col, self.row = k[1], k[2]
            elif k == "tab0":
                self.tab = 0
            elif k == "tab1":
                self.tab = 1
            elif k == "invest":
                self.invest()
            elif k == "reset":
                self.reset()
        if inp.pressed("back"):
            audio.play("click")
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 4))

    def draw(self, s):
        sv = self.app.save
        s.blit(__import__("aces.scenes.hangar", fromlist=["hangar_bg"]).hangar_bg(), (0, 0))
        top_bar(s, "ПИЛОТ", sv)
        self.hit.clear()
        lv, cur, need = PD.level_from_xp(sv.d["pilot"]["xp"])
        # шапка пилота
        hr = pygame.Rect(6, 28, W - 12, 30)
        ui.panel(s, hr, "dark", rivets=False)
        s.blit(icon("pilot"), (hr.left + 6, hr.top + 7))
        font.BIG.draw(s, f"УРОВЕНЬ {lv}", hr.left + 28, hr.top + 8, ui.YELLOW)
        ui.bar(s, hr.left + 150, hr.top + 9, 180, 6, cur / need if lv < PD.MAX_LEVEL else 1, ui.BLUE, segments=10)
        font.FONT.draw(s, f"ОПЫТ {cur}/{need}" if lv < PD.MAX_LEVEL else "МАКСИМУМ", hr.left + 150, hr.top + 18,
                       ui.GREY)
        pts = sv.perk_points()
        font.FONT.draw(s, f"ОЧКИ НАВЫКОВ: {pts}", hr.left + 345, hr.top + 11, ui.GREEN if pts else ui.GREY)
        for i, t in enumerate(("НАВЫКИ", "ДОСТИЖЕНИЯ")):
            r = pygame.Rect(hr.right - 196 + i * 98, hr.top + 5, 94, 20)
            ui.button(s, r, t, "hover" if self.tab == i else "normal")
            self.hit.add(r, f"tab{i}")
        if self.tab == 0:
            self.draw_perks(s, sv)
        else:
            self.draw_ach(s, sv)
        if self.msg_t > 0:
            ui.panel(s, (402, H - 40, W - 408, 18), "red", rivets=False)
            font.FONT.draw(s, self.msg, 402 + (W - 408) // 2, H - 34, ui.WHITE, align="center")
        bottom_hint(s, "СТРЕЛКИ - НАВЫК  ENTER - ВЛОЖИТЬ ОЧКО  Q/E - ВКЛАДКА  ESC - НАЗАД")

    def draw_perks(self, s, sv):
        tree = pygame.Rect(6, 62, 390, H - 84)
        ui.panel(s, tree, "dark")
        cw = (tree.width - 12) // 3
        for c, br in enumerate(PD.BRANCHES):
            x0 = tree.left + 6 + c * cw
            bp = sv.branch_points(br["id"])
            font.FONT.draw(s, br["name"].upper(), x0 + cw // 2, tree.top + 6, br["col"], align="center")
            font.FONT.draw(s, f"{bp} ОЧК.", x0 + cw // 2, tree.top + 16, ui.GREY, align="center")
            for row in range(6):
                p = self.perk_at(c, row)
                r = pygame.Rect(x0 + cw // 2 - 20, tree.top + 28 + row * 41, 40, 34)
                if row < 5:
                    s.fill((70, 70, 70), (r.centerx, r.bottom, 1, 7))
                unlocked = bp >= PD.row_requirement(row)
                rank = sv.perk_rank(p["id"])
                sel = (c, row) == (self.col, self.row)
                ui.panel(s, r, "sel" if sel else ("olive" if unlocked else "dark"), rivets=False)
                img = icon(p["icon"])
                if not unlocked:
                    img = img.copy()
                    img.fill((70, 70, 70, 255), special_flags=pygame.BLEND_RGBA_MULT)
                s.blit(img, (r.centerx - 8, r.top + 4))
                for k in range(len(p["ranks"])):
                    col = br["col"] if k < rank else (40, 42, 44)
                    s.fill(ui.BLACK, (r.centerx - 13 + k * 9, r.bottom - 9, 8, 6))
                    s.fill(col, (r.centerx - 12 + k * 9, r.bottom - 8, 6, 4))
                if rank:
                    pygame.draw.rect(s, br["col"], r, 1)
                if sel:
                    pygame.draw.rect(s, ui.YELLOW, r.inflate(2, 2), 1)
                if self.flash.get(p["id"], 0) > 0:
                    ov = pygame.Surface(r.size, pygame.SRCALPHA)
                    ov.fill((255, 240, 160, int(180 * self.flash[p["id"]] / 0.5)))
                    s.blit(ov, r.topleft)
                if not unlocked:
                    font.FONT.draw(s, str(PD.row_requirement(row)), r.right + 3, r.top + 2, ui.DGREY)
                self.hit.add(r, ("perk", c, row))
        # детали
        p = self.perk_at(self.col, self.row)
        br = PD.BRANCHES[self.col]
        dr = pygame.Rect(402, 62, W - 408, 196)
        ui.panel(s, dr, "dark")
        ui.panel(s, (dr.left + 8, dr.top + 8, 44, 44), "olive", rivets=False)
        s.blit(icon(p["icon"], 2), (dr.left + 14, dr.top + 14))
        font.FONT.draw(s, br["name"].upper(), dr.left + 60, dr.top + 10, br["col"])
        for i, ln in enumerate(font.BIG.wrap(p["name"].upper(), dr.width - 68)[:2]):
            font.BIG.draw(s, ln, dr.left + 60, dr.top + 22 + i * 16, ui.YELLOW)
        rank = sv.perk_rank(p["id"])
        y = dr.top + 62
        font.FONT.draw(s, f"РАНГ {rank}/{len(p['ranks'])}", dr.left + 10, y, ui.WHITE)
        y += 14
        y += font.FONT.draw_wrapped(s, p["desc"], dr.left + 10, y, dr.width - 20, ui.GREY, gap=10) + 6
        font.FONT.draw(s, f"ОТКРЫТИЕ РЯДА: {PD.row_requirement(p['row'])} ОЧК. В ВЕТКЕ", dr.left + 10, y, ui.DGREY)
        y += 14
        font.FONT.draw_wrapped(s, br["desc"], dr.left + 10, y, dr.width - 20, ui.DGREY, gap=10)
        ok, why = self.can_invest(p)
        r = pygame.Rect(dr.left, dr.bottom + 6, dr.width, 24)
        ui.button(s, r, "ВЛОЖИТЬ ОЧКО" if ok else why, "active" if ok else "disabled", icon="star")
        self.hit.add(r, "invest")
        spent = sum(sv.d["pilot"]["perks"].values())
        r2 = pygame.Rect(dr.left, dr.bottom + 34, dr.width, 18)
        ui.button(s, r2, f"СБРОСИТЬ НАВЫКИ ({500 * spent})", "normal" if spent else "disabled")
        self.hit.add(r2, "reset")

    def draw_ach(self, s, sv):
        r0 = pygame.Rect(6, 62, W - 12, H - 84)
        ui.panel(s, r0, "dark")
        done = len(sv.d["ach"])
        font.FONT.draw(s, f"ПОЛУЧЕНО {done}/{len(PD.ACHIEVEMENTS)}", r0.left + 8, r0.top + 6, ui.YELLOW)
        cw = (r0.width - 18) // 2
        for i, a in enumerate(PD.ACHIEVEMENTS):
            c, row = i % 2, i // 2
            r = pygame.Rect(r0.left + 6 + c * (cw + 6), r0.top + 18 + row * 23, cw, 21)
            got = a["id"] in sv.d["ach"]
            ui.panel(s, r, "olive" if got else "dark", rivets=False)
            s.blit(icon("medal" if got else "star_off"), (r.left + 3, r.top + 2))
            font.FONT.draw(s, a["name"].upper(), r.left + 22, r.top + 3, ui.YELLOW if got else ui.WHITE)
            val = min(progress.stat_value(sv, a["stat"]), a["goal"])
            if got:
                font.FONT.draw(s, "ПОЛУЧЕНО", r.right - 4, r.top + 3, ui.GREEN, align="right")
            else:
                font.FONT.draw(s, f"{val}/{a['goal']}", r.right - 4, r.top + 3, ui.GREY, align="right")
            font.FONT.draw(s, ("НАГРАДА: " + reward_text(a["reward"]))[:44], r.left + 22, r.top + 12, ui.DGREY)
            if not got:
                ui.bar(s, r.right - 60, r.top + 14, 56, 3, val / a["goal"], ui.BLUE)
