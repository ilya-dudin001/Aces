"""Сцена боя: мир + HUD + пауза."""
import random
import pygame

from ..app import Scene
from .. import ui, font, audio
from ..config import W, H, FIELD_X, FIELD_W
from ..game.world import World
from ..game.loadout import Loadout
from ..game.hud import HUD


class BattleScene(Scene):
    music = "battle"

    def __init__(self, app, mission):
        super().__init__(app)
        self.mission = mission
        st = app.save.d["settings"]
        self.lo = Loadout(app.save)
        self.world = World(mission, self.lo, st.get("difficulty", 1))
        self.hud = HUD(self.world, mission)
        self.field = pygame.Surface((FIELD_W, H))
        self.paused = False
        self.sel = 0
        self.hit = ui.Hit()
        self.autofire = st.get("autofire", True)
        self.done = False

    def update(self, dt, inp):
        if self.paused:
            opts = 3
            if inp.pressed("up"):
                self.sel = (self.sel - 1) % opts
                audio.play("move")
            if inp.pressed("down"):
                self.sel = (self.sel + 1) % opts
                audio.play("move")
            k = self.hit.at(inp.mouse)
            if k is not None and inp.mouse_moved:
                self.sel = k
            if inp.pressed("back") or inp.pressed("pause") and not inp.pressed("confirm"):
                self.paused = False
                return
            if inp.pressed("confirm") or (inp.click and k is not None):
                audio.play("click")
                if self.sel == 0:
                    self.paused = False
                elif self.sel == 1:
                    self.app.switch(LoadingScene(self.app, self.mission))
                else:
                    from .menu import MainMenu
                    self.app.switch(MainMenu(self.app))
            return
        if inp.pressed("pause"):
            self.paused = True
            self.sel = 0
            audio.play("click")
            return
        self.world.update(dt, inp, self.autofire)
        if self.world.result is not None and not self.done:
            self.done = True
            from .debrief import DebriefScene
            self.app.switch(DebriefScene(self.app, self.world.result, self.lo))

    def draw(self, surf):
        self.world.draw(self.field)
        sx = sy = 0
        if self.world.shake_amt > 0 and self.app.save.d["settings"].get("shake", True):
            a = int(self.world.shake_amt)
            sx, sy = random.randint(-a, a), random.randint(-a, a)
        surf.fill(ui.BLACK, (FIELD_X, 0, FIELD_W, H))
        surf.blit(self.field, (FIELD_X + sx, sy))
        self.hud.draw(surf)
        if self.paused:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 150))
            surf.blit(ov, (0, 0))
            ui.panel(surf, (W // 2 - 110, H // 2 - 90, 220, 190), "olive")
            font.BIG.draw(surf, "ПАУЗА", W // 2, H // 2 - 78, ui.YELLOW, align="center")
            font.FONT.draw(surf, f"МИССИЯ {self.mission['id']}  ·  СЛОЖНОСТЬ: {self.world.diff['name'].upper()}",
                           W // 2, H // 2 - 56, ui.GREY, align="center")
            self.hit.clear()
            for i, t in enumerate(("ПРОДОЛЖИТЬ", "ЗАНОВО", "В ГЛАВНОЕ МЕНЮ")):
                r = (W // 2 - 70, H // 2 - 40 + i * 28, 140, 22)
                ui.button(surf, r, t, "hover" if i == self.sel else "normal")
                self.hit.add(r, i)
            hy = H // 2 + 48
            for line in ("СТРЕЛКИ / WASD - ПОЛЁТ   X - АВИАУДАР",
                         "SHIFT - ФОРСАЖ   C - БОЧКА   ESC - ПАУЗА"):
                font.FONT.draw(surf, line, W // 2, hy, ui.GREY, align="center")
                hy += 12


TIPS = [
    "Сбейте всё звено целиком — выпадет бонус усиления «P».",
    "Авиаудар (X) уничтожает все вражеские пули на экране. Берегите его для босса.",
    "Комбо: сбивайте врагов без пауз — множитель очков растёт до ×6.",
    "Огневые точки боссов можно уничтожить отдельно — это ослабит их огонь и даст монеты.",
    "Бронебойные сердечники особенно полезны против танков, кораблей и бронепоезда.",
    "Звёзды миссии: победа, поражение 60% целей и потеря не более половины брони.",
    "Модули покупаются один раз — переставляйте их между самолётами бесплатно.",
    "Ракеты и бомбы — вторичное оружие. Ветка «Спецоружие» делает их грознее.",
    "Зажатая левая кнопка мыши ведёт самолёт за курсором.",
    "Перепроходите открытые миссии, чтобы накопить на новые самолёты и улучшения.",
    "Ракетоплан Me 163 атакует снизу — следите за красным «!» у нижнего края.",
    "Магнит трофеев собирает монеты с большого расстояния — меньше риска.",
]


class LoadingScene(Scene):
    """Экран подготовки к вылету: генерирует уровень, не подвешивая интерфейс."""

    def __init__(self, app, mission):
        super().__init__(app)
        self.mission = mission
        self.frames = 0
        self.tip = random.choice(TIPS)

    def enter(self):
        audio.music(None)

    def update(self, dt, inp):
        self.frames += 1
        if self.frames == 3:
            self.app.switch(BattleScene(self.app, self.mission))

    def draw(self, surf):
        from .. import data
        surf.fill(ui.BG)
        m = self.mission
        ui.panel(surf, (W // 2 - 200, H // 2 - 70, 400, 140), "olive")
        font.FONT.draw(surf, f"МИССИЯ {m['id']}  ·  {m['date'].upper()}", W // 2, H // 2 - 58, ui.GREY,
                       align="center")
        font.BIG.draw(surf, m["name"].upper(), W // 2, H // 2 - 44, ui.YELLOW, align="center")
        font.FONT.draw(surf, "ПОДГОТОВКА К ВЫЛЕТУ...", W // 2, H // 2 - 14, ui.WHITE, align="center")
        ui.bar(surf, W // 2 - 120, H // 2 + 2, 240, 5, min(1.0, self.frames / 3), ui.YELLOW)
        font.FONT.draw(surf, "СОВЕТ", W // 2, H // 2 + 20, ui.YELLOW, align="center")
        font.FONT.draw_wrapped(surf, self.tip, W // 2 - 185, H // 2 + 34, 370, ui.WHITE)
