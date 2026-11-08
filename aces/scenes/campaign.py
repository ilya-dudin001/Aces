"""Кампания: обзорная карта глав и карта главы с ветвящимися миссиями."""
import math
import numpy as np
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data
from .. import campaign_data as C
from ..config import W, H
from ..util import shade
from ..gfx import terrain as TR
from .common import top_bar, bottom_hint
from ..icons_proxy import get as icon
from ..game.missions import star_texts

MAP_RECT = pygame.Rect(8, 30, 404, 306)
SCALE = 2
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
CH_CENTER = {1: (148, 96), 2: (330, 110), 3: (290, 240), 4: (205, 118), 5: (275, 70)}
_BIG = None


def big_map():
    """Штабная карта Европы ×2 (numpy)."""
    global _BIG
    if _BIG is not None:
        return _BIG
    w, h = MAP_RECT.width * SCALE, MAP_RECT.height * SCALE
    mask_s = pygame.Surface((w, h))
    for poly in LAND:
        pygame.draw.polygon(mask_s, (255, 255, 255), [(x * SCALE, y * SCALE) for x, y in poly])
    land = pygame.surfarray.array3d(mask_s)[:, :, 0].T > 0
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    n = TR.vnoise(X / 20, Y / 20, 9) * 0.5 + TR._hash(X.astype(np.int64), Y.astype(np.int64), 4) * 0.5
    relief = TR.vnoise(X / 33, Y / 33, 2) > 0.66
    img = np.zeros((h, w, 3), np.float32)
    landc = np.array((196, 182, 138), np.float32)
    seac = np.array((132, 160, 168), np.float32)
    img[land] = landc * (0.92 + n[land, None] * 0.12)
    img[land & relief] *= 0.9
    img[~land] = seac * (0.94 + n[~land, None] * 0.08)
    near = np.zeros_like(land)
    for dx, dy in ((5, 0), (-5, 0), (0, 5), (0, -5), (3, 3), (-3, -3)):
        near |= np.roll(np.roll(land, dy, 0), dx, 1)
    img[near & ~land] *= 0.86
    edge = land & ~(np.roll(land, 1, 0) & np.roll(land, -1, 0) & np.roll(land, 1, 1) & np.roll(land, -1, 1))
    img[edge] = (92, 80, 56)
    for gx in range(0, w, 80):
        img[::2, gx] *= 0.85
    for gy in range(0, h, 80):
        img[gy, ::2] *= 0.85
    img = np.clip(img, 0, 255).astype(np.uint8)
    _BIG = pygame.surfarray.make_surface(np.ascontiguousarray(img.transpose(1, 0, 2)))
    return _BIG


def chapter_view(cid):
    """Фрагмент карты для главы (размер MAP_RECT)."""
    cx, cy = CH_CENTER[cid]
    w, h = MAP_RECT.size
    x0 = int(max(0, min(MAP_RECT.width * SCALE - w, cx * SCALE - w / 2)))
    y0 = int(max(0, min(MAP_RECT.height * SCALE - h, cy * SCALE - h / 2)))
    return big_map().subsurface((x0, y0, w, h))


def layout(ch):
    """Раскладка узлов миссий по глубине ветвления."""
    depth = {}
    for m in ch["missions"]:
        d = 0 if not m["req"] else 1 + max(depth[r] for r in m["req"])
        depth[m["id"]] = d
    cols = {}
    for m in ch["missions"]:
        cols.setdefault(depth[m["id"]], []).append(m["id"])
    maxd = max(cols)
    pos = {}
    for d, ids in cols.items():
        for i, mid in enumerate(ids):
            x = 48 + d * (MAP_RECT.width - 96) / max(1, maxd)
            y = MAP_RECT.height / 2 + (i - (len(ids) - 1) / 2) * 92
            y += math.sin(d * 1.7 + ch["id"]) * 26
            pos[mid] = (MAP_RECT.left + int(x), MAP_RECT.top + int(y))
    return pos


def draw_stars(s, x, y, n, scale=1, gap=14):
    for k in range(3):
        s.blit(icon("star" if k < n else "star_off", scale), (x + k * gap, y))


class ChapterSelectScene(Scene):
    music = "menu"

    def __init__(self, app, sel=None):
        super().__init__(app)
        sv = app.save
        if sel is None:
            sel = max([c["id"] for c in C.CHAPTERS if C.chapter_unlocked(sv, c["id"])])
        self.sel = sel - 1
        self.hit = ui.Hit()
        big_map()

    def open(self):
        ch = C.CHAPTERS[self.sel]
        if not C.chapter_unlocked(self.app.save, ch["id"]):
            audio.play("deny")
            return
        audio.play("click")
        self.app.switch(ChapterScene(self.app, ch["id"]))

    def update(self, dt, inp):
        n = len(C.CHAPTERS)
        if inp.pressed("up") or inp.pressed("left"):
            self.sel = (self.sel - 1) % n
            audio.play("move")
        if inp.pressed("down") or inp.pressed("right"):
            self.sel = (self.sel + 1) % n
            audio.play("move")
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved and isinstance(k, int):
            self.sel = k
        if inp.click and k is not None:
            if k == self.sel:
                self.open()
            self.sel = k
        if inp.pressed("confirm"):
            self.open()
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
        s.blit(pygame.transform.scale(big_map(), mr.size), mr.topleft)
        for i, ch in enumerate(C.CHAPTERS):
            cx, cy = CH_CENTER[ch["id"]]
            x, y = mr.left + cx, mr.top + cy
            un = C.chapter_unlocked(sv, ch["id"])
            done = sv.stars(C.chapter_final(ch)) > 0
            col = (60, 120, 60) if done else ((200, 50, 40) if un else (90, 90, 90))
            r = 14 if i == self.sel else 11
            if i == self.sel:
                pygame.draw.circle(s, (220, 60, 40), (x, y), r + 4 + int(math.sin(self.t * 5) * 2), 1)
            pygame.draw.circle(s, ui.BLACK, (x, y), r + 1)
            pygame.draw.circle(s, col, (x, y), r)
            pygame.draw.circle(s, shade(col, 1.4), (x - 3, y - 3), r // 3)
            font.BIG.draw(s, str(ch["id"]), x + 1, y - 6, ui.WHITE, align="center")
            if not un:
                s.blit(icon("lock"), (x + 8, y - 20))
            self.hit.add((x - 16, y - 16, 32, 32), i)
        # список глав
        pr = pygame.Rect(420, 30, W - 426, H - 52)
        ui.panel(s, pr, "dark")
        for i, ch in enumerate(C.CHAPTERS):
            r = pygame.Rect(pr.left + 6, pr.top + 6 + i * 58, pr.width - 12, 54)
            un = C.chapter_unlocked(sv, ch["id"])
            ui.panel(s, r, "sel" if i == self.sel else ("olive" if un else "dark"), rivets=False)
            if i == self.sel:
                s.fill(ui.YELLOW, (r.left, r.top, 2, r.height))
            font.FONT.draw(s, f"ГЛАВА {ch['id']}  ·  {ch['years']}", r.left + 8, r.top + 6, ui.GREY)
            font.BIG.draw(s, ch["name"].upper() if font.BIG.size(ch["name"].upper())[0] < r.width - 16 else "",
                          r.left + 8, r.top + 17, ui.YELLOW if un else ui.DGREY)
            if font.BIG.size(ch["name"].upper())[0] >= r.width - 16:
                font.FONT.draw(s, ch["name"].upper(), r.left + 8, r.top + 21, ui.YELLOW if un else ui.DGREY)
            st = C.chapter_stars(sv, ch["id"])
            mx = 3 * len(ch["missions"])
            s.blit(icon("star"), (r.left + 6, r.bottom - 17))
            font.FONT.draw(s, f"{st}/{mx}", r.left + 24, r.bottom - 13, ui.WHITE)
            done = sum(1 for m in ch["missions"] if sv.stars(m["id"]) > 0)
            ui.bar(s, r.left + 70, r.bottom - 12, r.width - 80, 4, done / len(ch["missions"]), ui.GREEN)
            if not un:
                font.FONT.draw(s, "ЗАКРЫТО", r.right - 8, r.top + 6, ui.RED, align="right")
            self.hit.add(r, i)
        bottom_hint(s, "СТРЕЛКИ - ГЛАВА  ENTER - ОТКРЫТЬ  ESC - МЕНЮ")


class ChapterScene(Scene):
    music = "menu"

    def __init__(self, app, cid, sel=None):
        super().__init__(app)
        self.ch = C.CHAPTER_BY_ID[cid]
        self.pos = layout(self.ch)
        sv = app.save
        ms = self.ch["missions"]
        if sel is None:
            cand = [i for i, m in enumerate(ms) if C.mission_unlocked(sv, m["id"]) and sv.stars(m["id"]) == 0]
            sel = cand[0] if cand else 0
        else:
            sel = [m["id"] for m in ms].index(sel) if isinstance(sel, str) else sel
        self.sel = sel
        self.hit = ui.Hit()
        self.view = chapter_view(cid).copy()
        dim = pygame.Surface(self.view.get_size(), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 40))
        self.view.blit(dim, (0, 0))

    def mission(self):
        return self.ch["missions"][self.sel]

    def launch(self):
        m = self.mission()
        if not C.mission_unlocked(self.app.save, m["id"]):
            audio.play("deny")
            return
        audio.play("click")
        from .battle import LoadingScene
        self.app.save.d["stats"]["flights"] += 1
        self.app.save.write()
        self.app.switch(LoadingScene(self.app, m))

    def update(self, dt, inp):
        n = len(self.ch["missions"])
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
                self.goto_hangar()
            elif k == "diff":
                st["difficulty"] = (st.get("difficulty", 1) + 1) % 3
                audio.play("click")
        if inp.pressed("confirm"):
            self.launch()
        if inp.pressed("alt"):
            self.goto_hangar()
        if inp.pressed("back"):
            audio.play("click")
            self.app.switch(ChapterSelectScene(self.app, self.ch["id"]))

    def goto_hangar(self):
        from .hangar import HangarScene
        cid, sel = self.ch["id"], self.mission()["id"]
        self.app.switch(HangarScene(self.app, back_to=lambda app: ChapterScene(app, cid, sel)))

    def draw(self, s):
        sv = self.app.save
        s.fill(ui.BG)
        top_bar(s, f"ГЛАВА {self.ch['id']}: {self.ch['name'].upper()}", sv)
        self.hit.clear()
        mr = MAP_RECT
        ui.panel(s, mr.inflate(8, 8), "olive")
        s.blit(self.view, mr.topleft)
        ms = self.ch["missions"]
        # связи
        for m in ms:
            b = self.pos[m["id"]]
            for r in m["req"]:
                a = self.pos[r]
                done = sv.stars(r) > 0
                col = (170, 40, 30) if done else (80, 74, 66)
                d = math.hypot(b[0] - a[0], b[1] - a[1])
                n = int(d / 5)
                for k in range(n):
                    if k % 2 == 0:
                        t = k / max(1, n)
                        s.fill(col, (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), 3, 3))
        for i, m in enumerate(ms):
            x, y = self.pos[m["id"]]
            un = C.mission_unlocked(sv, m["id"])
            stars = sv.stars(m["id"])
            sel = i == self.sel
            final = i == len(ms) - 1
            r = (12 if final else 10) + (2 if sel else 0)
            if sel:
                pygame.draw.circle(s, (220, 60, 40), (x, y), r + 4 + int(math.sin(self.t * 5) * 2), 1)
            col = (60, 120, 60) if stars else ((200, 50, 40) if un else (90, 90, 90))
            pygame.draw.circle(s, ui.BLACK, (x, y), r + 1)
            pygame.draw.circle(s, col, (x, y), r)
            ic = C.MISSION_TYPES[m["type"]]["icon"] if not m.get("boss") else "ace"
            s.blit(icon(ic), (x - 8, y - 8))
            font.FONT.draw(s, m["id"], x, y + r + 4, ui.WHITE, align="center")
            if stars:
                draw_stars(s, x - 21, y + r + 14, stars)
            if not un:
                s.blit(icon("lock"), (x + 6, y - r - 12))
            self.hit.add((x - 16, y - 16, 32, 32), i)
        # брифинг
        m = self.mission()
        pr = pygame.Rect(420, 30, W - 426, H - 52)
        ui.panel(s, pr, "dark")
        mt = C.MISSION_TYPES[m["type"]]
        font.FONT.draw(s, f"{m['id']}  ·  {mt['name'].upper()}", pr.left + 10, pr.top + 8, ui.GREY)
        font.FONT.draw(s, m["date"].upper(), pr.right - 10, pr.top + 8, ui.GREY, align="right")
        y = pr.top + 20
        for ln in font.BIG.wrap(m["name"].upper(), pr.width - 20)[:2]:
            font.BIG.draw(s, ln, pr.left + 10, y, ui.YELLOW)
            y += 17
        y += 2
        y += font.FONT.draw_wrapped(s, m["brief"], pr.left + 10, y, pr.width - 20, ui.WHITE, gap=9)
        y += 4
        info = [("ПОГОДА", C.TIMES[m["time"]] + ", " + C.WEATHER[m["weather"]].lower())]
        if m.get("boss"):
            info.append(("БОСС", data.BOSS_NAMES[m["boss"]]))
        for a, b in info:
            font.FONT.draw(s, a, pr.left + 10, y, ui.GREY)
            lines = font.FONT.wrap(b, pr.width - 80)
            for k, ln in enumerate(lines):
                font.FONT.draw(s, ln, pr.right - 10, y + k * 9, ui.WHITE, align="right")
            y += 9 * max(1, len(lines)) + 2
        font.FONT.draw(s, "ПРОТИВНИК", pr.left + 10, y + 3, ui.GREY)
        x = pr.left + 76
        th = "night" if m["time"] == "night" else m.get("theater")
        for eid, _ in m["air"][:5]:
            sp = assets.enemy(eid, th).get(0, 0)
            k = min(0.6, 18 / sp.get_height())
            sm = pygame.transform.scale(sp, (int(sp.get_width() * k), int(sp.get_height() * k)))
            s.blit(sm, (x, y - 4 + (18 - sm.get_height()) // 2))
            x += sm.get_width() + 2
        y += 18
        stars = sv.stars(m["id"])
        for k, txt in enumerate(star_texts(m)):
            s.blit(icon("star" if k < stars else "star_off"), (pr.left + 8, y - 4))
            font.FONT.draw(s, txt, pr.left + 26, y, ui.WHITE if k < stars else ui.GREY)
            y += 13
        font.FONT.draw(s, "НАГРАДА", pr.left + 10, y + 2, ui.GREY)
        ui.coins(s, pr.right - 10, y + 2, m["reward"], align="right")
        by = pr.bottom - 72
        diff = data.DIFFICULTY[sv.d["settings"].get("difficulty", 1)]["name"]
        r = pygame.Rect(pr.left + 10, by, pr.width - 20, 16)
        ui.button(s, r, f"СЛОЖНОСТЬ: {diff.upper()}  [Q/E]", "normal")
        self.hit.add(r, "diff")
        r = pygame.Rect(pr.left + 10, by + 20, pr.width - 20, 20)
        p = data.PLANE_BY_ID[sv.d["selected"]]
        ui.button(s, r, f"САМОЛЁТ: {p['short']}  [TAB]", "normal", icon="wingman")
        self.hit.add(r, "hangar")
        r = pygame.Rect(pr.left + 10, by + 44, pr.width - 20, 24)
        un = C.mission_unlocked(sv, m["id"])
        ui.button(s, r, "В БОЙ!" if un else "ЗАКРЫТО", "active" if un else "disabled", icon="medal")
        self.hit.add(r, "go")
        bottom_hint(s, "СТРЕЛКИ - МИССИЯ  ENTER - ВЫЛЕТ  TAB - АНГАР  Q/E - СЛОЖНОСТЬ  ESC - ГЛАВЫ")


CampaignScene = ChapterSelectScene
