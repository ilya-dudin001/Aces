"""Титульный экран, главное меню, настройки."""
import math
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data
from ..config import W, H, TITLE
from .common import backdrop, top_bar, bottom_hint, dim, Menu
from ..icons_proxy import get as icon


def draw_logo(s, cx, y, t):
    # «Крылья» из штрихов
    for k in range(6):
        ww = 120 - k * 16
        col = (240, 200, 80) if k % 2 == 0 else (160, 120, 40)
        s.fill(col, (cx - 150 - ww // 2 + k * 6, y + 14 + k * 3, ww, 2))
        s.fill(col, (cx + 150 - ww // 2 - k * 6, y + 14 + k * 3, ww, 2))
    font.HUGE.draw(s, "АСЫ НЕБА", cx + 2, y + 2, (60, 30, 10), shadow=None, align="center")
    font.HUGE.draw(s, "АСЫ НЕБА", cx, y, (250, 214, 90), shadow=(30, 20, 10), align="center")
    font.BIG.draw(s, "· 1944 ·", cx, y + 30, (236, 236, 228), align="center")
    sp = assets.plane_lod("spitfire", None, 2)
    big = sp.get(0, int(t * 30))
    s.blit(big, (cx - big.get_width() // 2, y - 64 + int(math.sin(t * 2) * 3)))


class TitleScene(Scene):
    music = "menu"

    def update(self, dt, inp):
        backdrop().update(dt)
        if inp.pressed("confirm") or inp.click or inp.pressed("fire"):
            audio.play("click")
            self.app.switch(MainMenu(self.app))
        if inp.pressed("back"):
            self.app.quit()

    def draw(self, s):
        backdrop().draw(s)
        dim(s, 90)
        draw_logo(s, W // 2, 120, self.t)
        if ui.blink(self.t, 1.0):
            font.BIG.draw(s, "НАЖМИТЕ ENTER", W // 2, 250, ui.WHITE, align="center")
        font.FONT.draw(s, "Аркадный авиасимулятор Второй мировой", W // 2, 290, ui.GREY, align="center")
        font.FONT.draw(s, "F11 - ПОЛНЫЙ ЭКРАН", W - 8, H - 12, ui.DGREY, align="right")
        from .. import __version__
        font.FONT.draw(s, "v" + __version__, 8, H - 12, ui.DGREY)


class MainMenu(Scene):
    music = "menu"

    def __init__(self, app, sel=0):
        super().__init__(app)
        items = [
            ("КАМПАНИЯ", "campaign", True, "map"),
            ("АНГАР", "hangar", True, "wingman"),
            ("МАСТЕРСКАЯ", "workshop", True, "engine"),
            ("ОСНАЩЕНИЕ", "modules", True, "gear"),
            ("ПИЛОТ", "pilot", True, "pilot"),
            ("НАСТРОЙКИ", "settings", True, "aim"),
        ]
        if app.in_sandbox:
            items += [("СНАБЖЕНИЕ", "shop", True, "crate"), ("В КАРЬЕРУ", "career", True, "medal")]
        else:
            items += [("ПЕСОЧНИЦА", "sandbox", True, "supply")]
        items.append(("ВЫХОД", "quit", True, "parachute"))
        self.menu = Menu(items, 40, 96, w=190, h=22, gap=5)
        self.menu.sel = min(sel, len(items) - 1)

    def update(self, dt, inp):
        backdrop().update(dt)
        k = self.menu.update(inp)
        if inp.pressed("back"):
            self.app.switch(TitleScene(self.app))
        if k == "campaign":
            from .campaign import ChapterSelectScene
            self.app.switch(ChapterSelectScene(self.app))
        elif k == "hangar":
            from .hangar import HangarScene
            self.app.switch(HangarScene(self.app))
        elif k == "workshop":
            from .hangar import WorkshopScene
            self.app.switch(WorkshopScene(self.app))
        elif k == "modules":
            from .equipment import EquipmentScene
            self.app.switch(EquipmentScene(self.app))
        elif k == "pilot":
            from .pilot import PilotScene
            self.app.switch(PilotScene(self.app))
        elif k == "settings":
            self.app.switch(SettingsScene(self.app))
        elif k == "sandbox":
            self.app.set_mode(True)
            self.app.switch(MainMenu(self.app, 0))
        elif k == "career":
            self.app.set_mode(False)
            self.app.switch(MainMenu(self.app, 6))
        elif k == "shop":
            from .sandbox_shop import SandboxShopScene
            self.app.switch(SandboxShopScene(self.app))
        elif k == "quit":
            self.app.quit()

    def draw(self, s):
        backdrop().draw(s)
        dim(s, 110)
        top_bar(s, "ГЛАВНОЕ МЕНЮ", self.app.save)
        font.HUGE.draw(s, "АСЫ НЕБА", 40, 46, ui.YELLOW)
        font.FONT.draw(s, "1944", 42, 76, ui.WHITE)
        if self.app.in_sandbox:
            ui.tab(s, 78, 74, "РЕЖИМ ПЕСОЧНИЦЫ", ui.GREEN)
        self.menu.draw(s)
        # Карточка текущего самолёта
        sv = self.app.save
        p = data.PLANE_BY_ID[sv.d["selected"]]
        r = pygame.Rect(W - 250, 60, 220, 250)
        ui.panel(s, r, "dark")
        font.FONT.draw(s, "ТЕКУЩИЙ САМОЛЁТ", r.centerx, r.top + 10, ui.GREY, align="center")
        sp = assets.plane_lod(p["id"], sv.skin_of(p["id"]), 3)
        big = sp.get(0, int(self.t * 30))
        s.blit(sp.shadow, (r.centerx - big.get_width() // 2 + 12, r.top + 32 + 18))
        s.blit(big, (r.centerx - big.get_width() // 2, r.top + 30 + int(math.sin(self.t * 2) * 2)))
        font.FONT.draw(s, p["name"], r.centerx, r.top + 160, ui.YELLOW, align="center")
        font.FONT.draw(s, p["nation"], r.centerx, r.top + 172, ui.GREY, align="center")
        lvp = sv.pilot_level()
        pts = sv.perk_points()
        font.FONT.draw(s, f"ПИЛОТ: УР. {lvp}" + (f"  · ОЧКОВ НАВЫКОВ: {pts}" if pts else ""), r.centerx, r.top + 182,
                       ui.GREEN if pts else ui.GREY, align="center")
        lv = sum(sv.level(p["id"], t["id"]) for t in data.TRACKS)
        mx = sum(t["max"] for t in data.TRACKS)
        font.FONT.draw(s, "УЛУЧШЕНИЯ", r.left + 14, r.top + 194, ui.GREY)
        ui.bar(s, r.left + 14, r.top + 204, r.width - 28, 4, lv / mx, ui.YELLOW, segments=mx // 3)
        from .. import parts_data
        eq = sv.equipment(p["id"])
        font.FONT.draw(s, f"ОСНАЩЕНИЕ {len(eq)}/9", r.left + 14, r.top + 212, ui.GREY)
        for i, c in enumerate(parts_data.CATEGORIES):
            pid = eq.get(c["id"])
            if pid:
                part = parts_data.PART_BY_ID[pid]
                s.blit(icon(part["icon"]), (r.left + 12 + i * 21, r.top + 224))
                s.fill(parts_data.RARITY[part["rarity"]]["col"], (r.left + 12 + i * 21, r.top + 241, 16, 1))

        if self.app.save.migrated and self.t < 10:
            ui.panel(s, (40, H - 44, 400, 24), "red", rivets=False)
            font.FONT.draw(s, "ОБНОВЛЕНИЕ: МОДУЛИ ЗАМЕНЕНЫ ОСНАЩЕНИЕМ, ИХ СТОИМОСТЬ ВОЗВРАЩЕНА", 240, H - 40,
                           ui.WHITE, align="center")
            font.FONT.draw(s, "КАМПАНИЯ ПЕРЕСТРОЕНА В ГЛАВЫ, ЗА ЗВЁЗДЫ НАЧИСЛЕН ОПЫТ ПИЛОТА", 240, H - 30,
                           ui.WHITE, align="center")
        bottom_hint(s, "ENTER - ВЫБОР   ESC - НАЗАД   МЫШЬ ПОДДЕРЖИВАЕТСЯ")


class SettingsScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.sel = 0
        self.confirm_reset = False
        self.hit = ui.Hit()

    def rows(self):
        st = self.app.save.d["settings"]
        return [
            ("Громкость музыки", f"{int(st['music'] * 100)}%", "music"),
            ("Громкость эффектов", f"{int(st['sfx'] * 100)}%", "sfx"),
            ("Полноэкранный режим", "ВКЛ" if st.get("fullscreen") else "ВЫКЛ", "fullscreen"),
            ("Масштаб изображения", "ЦЕЛЫЙ" if st.get("scale_mode", "integer") == "integer" else "ВО ВСЁ ОКНО",
             "scale_mode"),
            ("Автоматическая стрельба", "ВКЛ" if st.get("autofire", True) else "ВЫКЛ", "autofire"),
            ("Тряска экрана", "ВКЛ" if st.get("shake", True) else "ВЫКЛ", "shake"),
            ("Сложность", data.DIFFICULTY[st.get("difficulty", 1)]["name"], "difficulty"),
            ("Сбросить песочницу" if self.app.in_sandbox else "Сбросить прогресс", "ДА?" if self.confirm_reset else "",
             "reset"),
            ("Назад", "", "back"),
        ]

    def change(self, key, d):
        sv = self.app.save
        st = sv.d["settings"]
        if key in ("music", "sfx"):
            st[key] = round(max(0.0, min(1.0, st[key] + 0.1 * d)), 2)
            audio.set_volumes(st["sfx"], st["music"])
            audio.play("coin")
        elif key == "fullscreen":
            self.app.toggle_fullscreen()
        elif key == "scale_mode":
            st["scale_mode"] = "fit" if st.get("scale_mode", "integer") == "integer" else "integer"
            self.app.display.mode = st["scale_mode"]
            self.app.display.layout()
        elif key in ("autofire", "shake"):
            st[key] = not st.get(key, True)
        elif key == "difficulty":
            st["difficulty"] = (st.get("difficulty", 1) + d) % 3
        sv.write()

    def update(self, dt, inp):
        backdrop().update(dt)
        rows = self.rows()
        n = len(rows)
        if inp.pressed("up"):
            self.sel = (self.sel - 1) % n
            self.confirm_reset = False
            audio.play("move")
        if inp.pressed("down"):
            self.sel = (self.sel + 1) % n
            self.confirm_reset = False
            audio.play("move")
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved:
            self.sel = k
        key = rows[self.sel][2]
        if inp.pressed("left"):
            self.change(key, -1)
        if inp.pressed("right"):
            self.change(key, 1)
        if inp.wheel and key in ("music", "sfx"):
            self.change(key, inp.wheel)
        if inp.pressed("confirm") or (inp.click and k is not None):
            if key == "back":
                self.app.switch(MainMenu(self.app, 5))
            elif key == "reset":
                if self.confirm_reset:
                    self.app.save.reset()
                    self.confirm_reset = False
                    audio.play("boom")
                else:
                    self.confirm_reset = True
                    audio.play("deny")
            else:
                self.change(key, 1)
        if inp.pressed("back"):
            self.app.switch(MainMenu(self.app, 5))

    def draw(self, s):
        backdrop().draw(s)
        dim(s, 140)
        top_bar(s, "НАСТРОЙКИ", self.app.save)
        r = pygame.Rect(W // 2 - 190, 44, 380, 260)
        ui.panel(s, r, "olive")
        self.hit.clear()
        for i, (name, val, key) in enumerate(self.rows()):
            rr = pygame.Rect(r.left + 12, r.top + 10 + i * 27, r.width - 24, 23)
            ui.panel(s, rr, "sel" if i == self.sel else "dark", rivets=False)
            col = ui.YELLOW if i == self.sel else ui.WHITE
            if key == "reset":
                col = ui.RED if i == self.sel else (200, 120, 110)
            font.FONT.draw(s, name, rr.left + 10, rr.centery - 3, col)
            if key in ("music", "sfx"):
                v = self.app.save.d["settings"][key]
                ui.bar(s, rr.right - 130, rr.centery - 3, 80, 6, v, ui.YELLOW, segments=10)
            if val:
                font.FONT.draw(s, ("< " + val + " >") if i == self.sel and key not in ("reset", "back") else val,
                               rr.right - 10, rr.centery - 3, col, align="right")
            self.hit.add(rr, i)
        font.FONT.draw_wrapped(s, "УПРАВЛЕНИЕ: стрелки/WASD — полёт, ПРОБЕЛ/Z — огонь (если автоогонь выключен), "
                                  "X — авиаудар, SHIFT — форсаж, ESC — пауза, F11 — полный экран. Зажатая ЛКМ ведёт "
                                  "самолёт к курсору. Поддерживается геймпад.",
                               r.left, r.bottom + 8, r.width, ui.GREY)
