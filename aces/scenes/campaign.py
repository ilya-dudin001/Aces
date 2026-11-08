"""Карта кампании и брифинг миссий."""
import math
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data
from ..config import W, H
from ..util import fmt_money, shade, vnoise, hash2
from .common import top_bar, bottom_hint
from ..icons_proxy import get as icon

MAP_RECT = pygame.Rect(8, 30, 404, 306)
_MAP = None

LAND = [
    [(120, 50), (140, 40), (150, 60), (160, 90), (165, 115), (140, 118), (125, 110), (130, 90), (118, 70)],
    [(95, 80), (112, 75), (115, 95), (100, 105), (90, 95)],
    [(170, 128), (195, 112), (220, 98), (255, 90), (270, 80), (300, 84), (330, 76), (404, 70), (404, 226),
     (340, 230), (318, 250), (300, 238), (268, 214), (250, 232), (226, 214), (206, 236), (166, 244), (144, 214),
     (152, 172), (166, 150)],
    [(248, 72), (258, 42), (280, 12), (318, 0), (346, 0), (334, 30), (312, 56), (292, 68), (270, 74)],
    [(140, 306), (150, 272), (220, 262), (300, 274), (380, 280), (404, 290), (404, 306)],
    [(60, 0), (90, 0), (80, 20), (60, 14)],
]


def _poly_inside(pts, x, y):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            inside = not inside
        j = i
    return inside


def map_surface():
    """Бумажная штабная карта: море, суша, сетка координат."""
    global _MAP
    if _MAP is not None:
        return _MAP
    w, h = MAP_RECT.size
    s = pygame.Surface((w, h))
    land = pygame.Surface((w, h))
    land.fill((0, 0, 0))
    for poly in LAND:
        pygame.draw.polygon(land, (255, 255, 255), poly)
    for y in range(h):
        for x in range(w):
            n = vnoise(x * 0.05, y * 0.05, 9) * 0.5 + hash2(x, y, 4) * 0.5
            is_land = land.get_at((x, y))[0] > 0
            if is_land:
                base = (196, 182, 138)
                c = shade(base, 0.92 + n * 0.12)
                # рельеф
                if vnoise(x * 0.03, y * 0.03, 2) > 0.66:
                    c = shade(c, 0.9)
            else:
                base = (132, 160, 168)
                c = shade(base, 0.94 + n * 0.08)
                # штриховка береговой линии
                near = False
                for dx, dy in ((3, 0), (-3, 0), (0, 3), (0, -3)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < w and 0 <= yy < h and land.get_at((xx, yy))[0] > 0:
                        near = True
                        break
                if near:
                    c = shade(c, 0.86)
            s.set_at((x, y), c)
    # контуры суши
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            a = land.get_at((x, y))[0] > 0
            if a and (land.get_at((x + 1, y))[0] == 0 or land.get_at((x, y + 1))[0] == 0 or
                      land.get_at((x - 1, y))[0] == 0 or land.get_at((x, y - 1))[0] == 0):
                s.set_at((x, y), (92, 80, 56))
    for gx in range(0, w, 40):
        for y in range(0, h, 2):
            s.set_at((gx, y), shade(s.get_at((gx, y))[:3], 0.85))
    for gy in range(0, h, 40):
        for x in range(0, w, 2):
            s.set_at((x, gy), shade(s.get_at((x, gy))[:3], 0.85))
    _MAP = s
    return s


THEME_NAMES = {"channel": "Море", "normandy": "Поля и деревни", "desert": "Пустыня", "steppe": "Степь",
               "winter": "Зимний лес", "fjord": "Фьорды", "industrial": "Промзона, ночь", "city": "Руины города"}


class CampaignScene(Scene):
    music = "menu"

    def __init__(self, app, sel=None):
        super().__init__(app)
        sv = app.save
        if sel is None:
            sel = min(sv.max_mission_done() + 1, len(data.MISSIONS))
        self.sel = sel - 1
        self.hit = ui.Hit()
        map_surface()

    def mission(self):
        return data.MISSIONS[self.sel]

    def launch(self):
        m = self.mission()
        if not self.app.save.mission_unlocked(m["id"]):
            audio.play("deny")
            return
        audio.play("click")
        from .battle import LoadingScene
        self.app.save.d["stats"]["flights"] += 1
        self.app.save.write()
        self.app.switch(LoadingScene(self.app, m))

    def update(self, dt, inp):
        n = len(data.MISSIONS)
        if inp.pressed("left") or inp.pressed("up"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("right") or inp.pressed("down"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        st = self.app.save.d["settings"]
        if inp.pressed("tab_l"):
            st["difficulty"] = (st.get("difficulty", 1) - 1) % 3
            audio.play("click")
        if inp.pressed("tab_r"):
            st["difficulty"] = (st.get("difficulty", 1) + 1) % 3
            audio.play("click")
        k = self.hit.at(inp.mouse)
        if inp.click and k is not None:
            if isinstance(k, int):
                self.sel = k
                audio.play("move")
            elif k == "go":
                self.launch()
            elif k == "hangar":
                from .hangar import HangarScene
                self.app.switch(HangarScene(self.app, back_to=lambda app: CampaignScene(app, self.sel + 1)))
            elif k == "diff":
                st["difficulty"] = (st.get("difficulty", 1) + 1) % 3
                audio.play("click")
        if inp.pressed("confirm"):
            self.launch()
        if inp.pressed("alt"):
            from .hangar import HangarScene
            self.app.switch(HangarScene(self.app, back_to=lambda app: CampaignScene(app, self.sel + 1)))
        if inp.pressed("back"):
            audio.play("click")
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 0))

    def draw(self, s):
        sv = self.app.save
        s.fill(ui.BG)
        top_bar(s, "КАМПАНИЯ", sv)
        self.hit.clear()
        mr = MAP_RECT
        ui.panel(s, mr.inflate(8, 8), "olive")
        s.blit(map_surface(), mr.topleft)
        # маршрут
        pts = [(mr.left + m["map_pos"][0], mr.top + m["map_pos"][1]) for m in data.MISSIONS]
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            done = sv.stars(i + 1) > 0
            col = (160, 40, 30) if done else (90, 80, 70)
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            n = int(d / 5)
            for k in range(n):
                if k % 2 == 0:
                    t = k / max(1, n)
                    x = a[0] + (b[0] - a[0]) * t
                    y = a[1] + (b[1] - a[1]) * t
                    s.fill(col, (int(x), int(y), 2, 2))
        for i, m in enumerate(data.MISSIONS):
            x, y = pts[i]
            unlocked = sv.mission_unlocked(m["id"])
            stars = sv.stars(m["id"])
            sel = i == self.sel
            r = 8 if sel else 6
            if sel:
                rr = 11 + int(math.sin(self.t * 5) * 2)
                pygame.draw.circle(s, (220, 60, 40), (x, y), rr, 1)
            col = (200, 50, 40) if unlocked and not stars else ((60, 120, 60) if stars else (90, 90, 90))
            pygame.draw.circle(s, ui.BLACK, (x, y), r + 1)
            pygame.draw.circle(s, col, (x, y), r)
            pygame.draw.circle(s, shade(col, 1.4), (x - 2, y - 2), max(1, r // 3))
            font.FONT.draw(s, str(m["id"]), x + 1, y - 3, ui.WHITE, align="center")
            if stars:
                for k in range(3):
                    s.blit(icon("star" if k < stars else "star_off"), (x - 22 + k * 14, y + 9))
            if not unlocked:
                s.blit(icon("lock"), (x + 6, y - 16))
            self.hit.add((x - 12, y - 12, 24, 24), i)
        # --- панель брифинга ---
        m = self.mission()
        pr = pygame.Rect(420, 30, W - 426, H - 52)
        ui.panel(s, pr, "dark")
        font.FONT.draw(s, f"МИССИЯ {m['id']}", pr.left + 10, pr.top + 10, ui.GREY)
        font.FONT.draw(s, m["date"].upper(), pr.right - 10, pr.top + 10, ui.GREY, align="right")
        lines = font.BIG.wrap(m["name"].upper(), pr.width - 20)
        y = pr.top + 22
        for ln in lines[:2]:
            font.BIG.draw(s, ln, pr.left + 10, y, ui.YELLOW)
            y += 18
        y += 4
        y += font.FONT.draw_wrapped(s, m["brief"], pr.left + 10, y, pr.width - 20, ui.WHITE, gap=10)
        y += 6
        info = [("Местность", THEME_NAMES[m["theme"]]), ("Цель", data.BOSS_NAMES[m["boss"]]),
                ("Длительность", f"~{m['duration'] // 60}:{m['duration'] % 60:02d} + босс")]
        for a, b in info:
            font.FONT.draw(s, a.upper(), pr.left + 10, y, ui.GREY)
            lines = font.FONT.wrap(b, pr.width - 110)
            for k, ln in enumerate(lines):
                font.FONT.draw(s, ln, pr.right - 10, y + k * 10, ui.WHITE, align="right")
            y += 10 * max(1, len(lines)) + 2
        # противник
        font.FONT.draw(s, "ПРОТИВНИК", pr.left + 10, y + 2, ui.GREY)
        x = pr.left + 80
        for eid, _ in m["air"][:5]:
            sp = assets.enemy(eid, m.get("theater")).get(0, 0)
            k = min(0.66, 20 / sp.get_height())
            sm = pygame.transform.scale(sp, (int(sp.get_width() * k), int(sp.get_height() * k)))
            s.blit(sm, (x, y - 6 + (20 - sm.get_height()) // 2))
            x += sm.get_width() + 2
        y += 22
        # награда и звёзды
        font.FONT.draw(s, "НАГРАДА", pr.left + 10, y, ui.GREY)
        ui.coins(s, pr.right - 10, y, m["reward"], align="right")
        y += 12
        stars = sv.stars(m["id"])
        for k in range(3):
            s.blit(icon("star" if k < stars else "star_off"), (pr.left + 10 + k * 18, y))
        best = sv.d["missions"].get(str(m["id"]), {}).get("score", 0)
        if best:
            font.FONT.draw(s, f"РЕКОРД {best}", pr.right - 10, y + 5, ui.WHITE, align="right")
        font.FONT.draw(s, "* ПОБЕДА  * 60% ЦЕЛЕЙ  * УРОН < 50%", pr.centerx, y + 20, ui.DGREY, align="center")
        # кнопки
        by = pr.bottom - 76
        diff = data.DIFFICULTY[sv.d["settings"].get("difficulty", 1)]["name"]
        r = pygame.Rect(pr.left + 10, by, pr.width - 20, 18)
        ui.button(s, r, f"СЛОЖНОСТЬ: {diff.upper()}  [Q/E]", "normal")
        self.hit.add(r, "diff")
        r = pygame.Rect(pr.left + 10, by + 22, pr.width - 20, 20)
        p = data.PLANE_BY_ID[sv.d["selected"]]
        ui.button(s, r, f"САМОЛЁТ: {p['short']}  [TAB]", "normal", icon="wingman")
        self.hit.add(r, "hangar")
        r = pygame.Rect(pr.left + 10, by + 46, pr.width - 20, 24)
        unlocked = sv.mission_unlocked(m["id"])
        ui.button(s, r, "В БОЙ!" if unlocked else "ЗАКРЫТО", "active" if unlocked else "disabled", icon="medal")
        self.hit.add(r, "go")
        bottom_hint(s, "СТРЕЛКИ - МИССИЯ  ENTER - ВЫЛЕТ  TAB - АНГАР  Q/E - СЛОЖНОСТЬ  ESC - МЕНЮ")
