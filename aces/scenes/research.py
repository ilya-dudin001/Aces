"""Исследования: дерево самолётов и модули выбранного самолёта (в духе World of Tanks)."""
import pygame

from ..app import Scene
from .. import ui, font, audio, assets, data, research_data as R
from ..config import W, H
from ..util import fmt_money
from .common import top_bar, bottom_hint
from .hangar import hangar_bg, draw_plane_big
from ..icons_proxy import get as icon
from ..game.loadout import Loadout


# ------------------------------------------------------------------
# ЛОГИКА
# ------------------------------------------------------------------
def plane_state(sv, pid):
    """Состояние самолёта в дереве.

    status: owned | researched | available | locked
    parent/req — лучший родитель для исследования (у кого выполнено требование
    и больше опыта) или первый родитель, если требование нигде не выполнено."""
    node = R.TREE[pid]
    st = dict(status="locked", parent=None, req=None, cost=node["xp"])
    if sv.owns(pid):
        st["status"] = "owned"
        return st
    if sv.plane_researched(pid):
        st["status"] = "researched"
        return st
    ready = [(par, req) for par, req in node["parents"] if sv.owns(par) and sv.researched(par, req)]
    if ready:
        par, req = max(ready, key=lambda pr: sv.plane_xp(pr[0]))
        st.update(status="available", parent=par, req=req)
    elif node["parents"]:
        par, req = node["parents"][0]
        st.update(parent=par, req=req)
    return st


def research_plane(sv, pid, use_free):
    st = plane_state(sv, pid)
    if st["status"] != "available":
        return "locked"
    if not sv.pay_xp(st["parent"], st["cost"], use_free):
        return "noxp"
    sv.set_plane_researched(pid)
    sv.write()
    return "ok"


def module_state(sv, pid, module_id):
    """installed | bought | researched | available | locked"""
    slot, step = R.parse(module_id)
    if sv.bought(pid, module_id):
        return "installed" if sv.installed(pid)[slot] == step else "bought"
    if sv.researched(pid, module_id):
        return "researched"
    if all(sv.researched(pid, r) for r in R.requirements(module_id)):
        return "available"
    return "locked"


def module_label(pid, module_id):
    slot, step = R.parse(module_id)
    return R.module_name(pid, slot, step)


def draw_xp(s, x, y, amount, col=ui.BLUE, kind="xp", align="left"):
    txt = fmt_money(amount)
    w = font.FONT.size(txt)[0] + 14
    if align == "right":
        x -= w
    s.blit(icon(kind), (x - 3, y - 5))
    font.FONT.draw(s, txt, x + 12, y, col)
    return w


def mini_plane(s, pid, cx, cy, skin=None):
    sp = assets.player[pid].get(0, 0)
    sm = pygame.transform.scale(sp, (sp.get_width() * 2 // 3, sp.get_height() * 2 // 3))
    s.blit(sm, (cx - sm.get_width() // 2, cy - sm.get_height() // 2))


def plane_node(s, r, sv, pid, sel, t):
    """Карточка самолёта в дереве."""
    p = data.PLANE_BY_ID[pid]
    st = plane_state(sv, pid)
    stt = st["status"]
    style = {"owned": "olive", "researched": "steel", "available": "dark", "locked": "dark"}[stt]
    ui.panel(s, r, "sel" if sel else style, rivets=False)
    if stt == "owned":
        s.fill(ui.GREEN, (r.left, r.top, 2, r.height))
    elif stt == "researched":
        s.fill(ui.BLUE, (r.left, r.top, 2, r.height))
    elif stt == "available":
        pygame.draw.rect(s, ui.YELLOW, r, 1)
    if sel:
        pygame.draw.rect(s, ui.YELLOW, r.inflate(2, 2), 1)
    mini_plane(s, pid, r.right - 16, r.top + 18)
    col = ui.YELLOW if sel else (ui.DGREY if stt == "locked" else ui.WHITE)
    font.FONT.draw(s, p["short"], r.left + 5, r.top + 5, col)
    if stt == "owned":
        tag, tcol = ("В БОЮ", ui.GREEN) if pid == sv.d["selected"] else \
            (("ЭЛИТА", ui.YELLOW) if sv.elite(pid) else ("ЕСТЬ", ui.GREY))
    else:
        tag, tcol = {"researched": ("ИЗУЧЕН", ui.BLUE), "available": ("ДОСТУПЕН", ui.YELLOW),
                     "locked": ("", ui.DGREY)}[stt]
    font.FONT.draw(s, tag, r.left + 5, r.top + 16, tcol)
    y = r.bottom - 12
    if stt == "owned":
        draw_xp(s, r.left + 5, y, sv.plane_xp(pid))
    elif stt == "researched":
        ui.coins(s, r.left + 5, y, p["price"], ui.YELLOW if sv.coins >= p["price"] else ui.RED)
    elif stt == "available":
        ok = sv.can_pay_xp(st["parent"], st["cost"])
        draw_xp(s, r.left + 5, y, st["cost"], ui.BLUE if ok else ui.RED)
    else:
        s.blit(icon("lock"), (r.right - 18, r.bottom - 17))
        draw_xp(s, r.left + 5, y, st["cost"], ui.DGREY)


# ------------------------------------------------------------------
# ДЕРЕВО
# ------------------------------------------------------------------
COL_X0, COL_STEP, NODE_W, NODE_H = 10, 104, 92, 46
LANE_Y0, LANE_H = 40, 70


def node_rect(pid):
    n = R.TREE[pid]
    return pygame.Rect(COL_X0 + n["col"] * COL_STEP, LANE_Y0 + n["row"] * LANE_H + 14, NODE_W, NODE_H)


class ResearchScene(Scene):
    music = "hangar"

    def __init__(self, app, sel=None, back_to=None):
        super().__init__(app)
        self.ids = [p["id"] for p in data.PLANES]
        self.sel = sel if sel in self.ids else app.save.d["selected"]
        self.back_to = back_to
        self.hit = ui.Hit()
        self.msg, self.msg_t = "", 0.0

    def say(self, m):
        self.msg, self.msg_t = m, 2.2

    def move(self, dx, dy):
        cur = node_rect(self.sel).center
        best, bd = None, 1e9
        for pid in self.ids:
            if pid == self.sel:
                continue
            c = node_rect(pid).center
            vx, vy = c[0] - cur[0], c[1] - cur[1]
            along = vx * dx + vy * dy
            if along <= 0:
                continue
            side = abs(vx * dy) + abs(vy * dx)
            d = along + side * 2.5
            if d < bd:
                best, bd = pid, d
        if best:
            self.sel = best
            audio.play("move")

    # --- действия ---
    def primary(self):
        sv = self.app.save
        pid = self.sel
        p = data.PLANE_BY_ID[pid]
        st = plane_state(sv, pid)
        if st["status"] == "owned":
            self.open_modules()
        elif st["status"] == "researched":
            if sv.spend(p["price"]):
                sv.d["planes"].append(pid)
                sv.d["selected"] = pid
                sv.write()
                audio.play("buy")
                self.say(f"КУПЛЕН {p['short']}!")
            else:
                audio.play("deny")
                self.say("НЕДОСТАТОЧНО МОНЕТ")
        else:
            self.research(False)

    def research(self, use_free):
        sv = self.app.save
        res = research_plane(sv, self.sel, use_free)
        if res == "ok":
            audio.play("buy")
            self.say(f"{data.PLANE_BY_ID[self.sel]['short']} ИЗУЧЕН!")
        elif res == "noxp":
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО ОПЫТА")
        else:
            audio.play("deny")
            st = plane_state(sv, self.sel)
            if st["parent"] and not sv.owns(st["parent"]):
                self.say(f"СНАЧАЛА НУЖЕН {data.PLANE_BY_ID[st['parent']]['short']}")
            elif st["parent"]:
                self.say("ИЗУЧИТЕ НУЖНЫЙ МОДУЛЬ")
            else:
                self.say("УЖЕ ИЗУЧЕН")

    def secondary(self):
        sv = self.app.save
        st = plane_state(sv, self.sel)
        if st["status"] == "owned":
            sv.d["selected"] = self.sel
            sv.write()
            audio.play("buy")
            self.say(f"{data.PLANE_BY_ID[self.sel]['short']} ГОТОВ К ВЫЛЕТУ")
        elif st["status"] in ("available", "locked"):
            self.research(True)
        else:
            audio.play("deny")

    def open_modules(self):
        sv = self.app.save
        if sv.owns(self.sel):
            audio.play("click")
            sel, back = self.sel, self.back_to
            self.app.switch(ModulesScene(self.app, sel, back_to=lambda app: ResearchScene(app, sel, back)))
        else:
            audio.play("deny")
            self.say("СНАЧАЛА КУПИТЕ САМОЛЁТ")

    def back(self):
        audio.play("click")
        if self.back_to:
            self.app.switch(self.back_to(self.app))
        else:
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 2))

    def update(self, dt, inp):
        self.msg_t -= dt
        if inp.pressed("left"):
            self.move(-1, 0)
        if inp.pressed("right"):
            self.move(1, 0)
        if inp.pressed("up"):
            self.move(0, -1)
        if inp.pressed("down"):
            self.move(0, 1)
        k = self.hit.at(inp.mouse)
        if inp.click and k is not None:
            if k in self.ids:
                if k == self.sel:
                    self.primary()
                else:
                    self.sel = k
                    audio.play("move")
            elif k == "primary":
                self.primary()
            elif k == "secondary":
                self.secondary()
            elif k == "back":
                self.back()
        if inp.pressed("confirm"):
            self.primary()
        if inp.pressed("alt"):
            self.secondary()
        if inp.pressed("tab_r"):
            self.open_modules()
        if inp.pressed("back"):
            self.back()

    def draw_links(self, s, sv):
        for cid, node in R.TREE.items():
            b = node_rect(cid)
            for par, req in node["parents"]:
                a = node_rect(par)
                if sv.plane_researched(cid):
                    col = (120, 170, 90)
                elif sv.owns(par) and sv.researched(par, req):
                    col = ui.YELLOW
                else:
                    col = (90, 92, 86)
                if a.left == b.left:  # одна колонка — вертикальная связь
                    x = a.centerx
                    pygame.draw.line(s, col, (x, a.bottom), (x, b.top - 3), 2)
                    pygame.draw.polygon(s, col, [(x - 3, b.top - 4), (x + 3, b.top - 4), (x, b.top - 1)])
                    continue
                y0, y1 = a.centery, b.centery
                mx = b.left - 7
                pygame.draw.line(s, col, (a.right, y0), (mx, y0), 2)
                pygame.draw.line(s, col, (mx, y0), (mx, y1), 2)
                pygame.draw.line(s, col, (mx, y1), (b.left - 3, y1), 2)
                pygame.draw.polygon(s, col, [(b.left - 4, y1 - 3), (b.left - 4, y1 + 3), (b.left - 1, y1)])

    def draw(self, s):
        sv = self.app.save
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "ИССЛЕДОВАНИЯ", sv)
        self.hit.clear()
        # полосы наций и эпохи
        for i, name in enumerate(R.ROWS):
            y = LANE_Y0 + i * LANE_H
            ov = pygame.Surface((W - 12, LANE_H - 4), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 70 if i % 2 == 0 else 40))
            s.blit(ov, (6, y))
            font.FONT.draw(s, name, 12, y + 4, ui.GREY)
        for c, name in enumerate(R.COLS):
            font.FONT.draw(s, f"ЭПОХА {name}", COL_X0 + c * COL_STEP + NODE_W // 2, 29, ui.DGREY, align="center")
        self.draw_links(s, sv)
        for pid in self.ids:
            r = node_rect(pid)
            plane_node(s, r, sv, pid, pid == self.sel, self.t)
            self.hit.add(r, pid)
        self.draw_info(s, sv)
        if self.msg_t > 0:
            ui.panel(s, (W // 2 - 130, 238, 260, 18), "red", rivets=False)
            font.FONT.draw(s, self.msg, W // 2, 244, ui.WHITE, align="center")
        bottom_hint(s, "СТРЕЛКИ - ВЫБОР  ENTER - ДЕЙСТВИЕ  TAB - СО СВОБОДНЫМ ОПЫТОМ  E - МОДУЛИ  ESC - НАЗАД")

    def draw_info(self, s, sv):
        pid = self.sel
        p = data.PLANE_BY_ID[pid]
        st = plane_state(sv, pid)
        r = pygame.Rect(6, 254, W - 12, H - 274)
        ui.panel(s, r, "dark")
        draw_plane_big(s, pid, r.left + 42, r.centery, self.t, 2, skin=sv.skin_of(pid))
        x = r.left + 84
        font.BIG.draw(s, p["short"], x, r.top + 7, ui.YELLOW)
        font.FONT.draw(s, f"{p['name']} · {p['nation']} · ЭПОХА {R.COLS[R.TREE[pid]['col']]}", x, r.top + 26,
                       ui.GREY)
        stt = st["status"]
        y = r.top + 40
        if stt == "owned":
            n_res = sum(1 for m in R.all_modules() if sv.researched(pid, m))
            n_all = len(R.all_modules())
            font.FONT.draw(s, f"МОДУЛИ: ИЗУЧЕНО {n_res} ИЗ {n_all}" + ("  · ЭЛИТНЫЙ" if sv.elite(pid) else ""),
                           x, y, ui.GREEN)
            draw_xp(s, x, y + 14, sv.plane_xp(pid))
            font.FONT.draw(s, "ОПЫТ САМОЛЁТА", x + 70, y + 14, ui.GREY)
        elif stt == "researched":
            font.FONT.draw(s, "ИЗУЧЕН. МОЖНО КУПИТЬ.", x, y, ui.BLUE)
            font.FONT.draw(s, "ОСОБЕННОСТЬ: " + p["trait"].upper(), x, y + 14, ui.GREY)
        else:
            par = st["parent"]
            if par:
                pp = data.PLANE_BY_ID[par]
                req = module_label(par, st["req"])
                done = sv.owns(par) and sv.researched(par, st["req"])
                font.FONT.draw(s, f"ИЗУЧАЕТСЯ С {pp['short']}: НУЖЕН «{req}»", x, y,
                               ui.GREEN if done else ui.RED)
                font.FONT.draw(s, "ОПЫТ", x, y + 14, ui.GREY)
                draw_xp(s, x + 30, y + 14, sv.plane_xp(par) if sv.owns(par) else 0)
                font.FONT.draw(s, "/", x + 92, y + 14, ui.GREY)
                draw_xp(s, x + 102, y + 14, st["cost"], ui.WHITE)
                others = [data.PLANE_BY_ID[a]["short"] for a, _ in R.TREE[pid]["parents"] if a != par]
                if others:
                    font.FONT.draw(s, "ИЛИ С " + ", ".join(others), x, y + 28, ui.GREY)
        draw_xp(s, r.right - 196, r.top + 8, sv.free_xp, ui.GREEN, kind="fxp")
        font.FONT.draw(s, "СВОБОДНЫЙ ОПЫТ", r.right - 140, r.top + 8, ui.GREY)
        # кнопки
        if stt == "owned":
            b1 = ("МОДУЛИ", "normal", "engine")
            sel = pid == sv.d["selected"]
            b2 = ("ВЫБРАН" if sel else "В БОЙ НА НЁМ", "disabled" if sel else "normal", "star")
        elif stt == "researched":
            b1 = (f"КУПИТЬ {fmt_money(p['price'])}", "active" if sv.coins >= p["price"] else "disabled", "coin")
            b2 = ("—", "disabled", None)
        else:
            ok = stt == "available" and sv.can_pay_xp(st["parent"], st["cost"])
            okf = stt == "available" and sv.can_pay_xp(st["parent"], st["cost"], True)
            b1 = ("ИЗУЧИТЬ", "active" if ok else "disabled", "xp")
            b2 = ("+ СВОБОДНЫЙ ОПЫТ", "normal" if okf and not ok else "disabled", "fxp")
        bx = r.right - 200
        for i, ((txt, state, ic), key) in enumerate(((b1, "primary"), (b2, "secondary"),
                                                     (("НАЗАД", "normal", None), "back"))):
            br = pygame.Rect(bx, r.top + 22 + i * 19, 194, 17)
            ui.button(s, br, txt, state, icon=ic)
            self.hit.add(br, key)


# ------------------------------------------------------------------
# МОДУЛИ САМОЛЁТА
# ------------------------------------------------------------------
GRID_X, GRID_Y, LABEL_W, CELL_W, CELL_H, CELL_GAP, ROW_H = 6, 54, 78, 80, 31, 4, 34


def cell_rect(row, step):
    return pygame.Rect(GRID_X + LABEL_W + 4 + step * (CELL_W + CELL_GAP), GRID_Y + row * ROW_H, CELL_W, CELL_H)


class ModulesScene(Scene):
    music = "hangar"

    def __init__(self, app, plane_id=None, back_to=None):
        super().__init__(app)
        sv = app.save
        self.owned = [p["id"] for p in data.PLANES if sv.owns(p["id"])]
        pid = plane_id or sv.d["selected"]
        self.pi = self.owned.index(pid) if pid in self.owned else 0
        self.back_to = back_to
        self.row, self.col = 0, 1
        self.hit = ui.Hit()
        self.msg, self.msg_t = "", 0.0
        self.flash = {}

    @property
    def pid(self):
        return self.owned[self.pi]

    def kids(self):
        return R.children(self.pid)

    def say(self, m):
        self.msg, self.msg_t = m, 2.2

    def selected(self):
        """('module', id) | ('plane', id) | None"""
        if self.row < len(R.SLOTS):
            slot = R.SLOTS[self.row]["id"]
            if self.col < R.steps(slot):
                return "module", R.mid(slot, self.col)
            return None
        kids = self.kids()
        if self.col < len(kids):
            return "plane", kids[self.col][0]
        return None

    def clamp(self):
        if self.row < len(R.SLOTS):
            self.col = max(0, min(self.col, R.steps(R.SLOTS[self.row]["id"]) - 1))
        else:
            self.col = max(0, min(self.col, len(self.kids()) - 1))

    def switch_plane(self, d):
        self.pi = (self.pi + d) % len(self.owned)
        self.clamp()
        audio.play("click")

    # --- действия ---
    def primary(self):
        sv = self.app.save
        it = self.selected()
        if not it:
            return
        kind, ident = it
        if kind == "plane":
            st = plane_state(sv, ident)
            if st["status"] in ("owned", "researched"):
                from .hangar import HangarScene
                audio.play("click")
                self.app.switch(HangarScene(self.app, ident))
                return
            self.research_plane(False)
            return
        state = module_state(sv, self.pid, ident)
        if state == "researched":
            cost = R.module_price(self.pid, ident)
            if sv.spend(cost):
                sv.set_bought(self.pid, ident)
                sv.write()
                audio.play("buy")
                self.flash[(self.row, self.col)] = 0.5
                self.say(f"УСТАНОВЛЕН: {module_label(self.pid, ident).upper()}"[:44])
            else:
                audio.play("deny")
                self.say("НЕДОСТАТОЧНО МОНЕТ")
        elif state in ("available", "locked"):
            self.research_module(False)
        else:
            audio.play("deny")
            self.say("МОДУЛЬ УЖЕ КУПЛЕН")

    def secondary(self):
        it = self.selected()
        if not it:
            return
        if it[0] == "plane":
            self.research_plane(True)
        else:
            self.research_module(True)

    def research_module(self, use_free):
        sv = self.app.save
        _, ident = self.selected()
        state = module_state(sv, self.pid, ident)
        if state == "locked":
            audio.play("deny")
            self.say("СНАЧАЛА ИЗУЧИТЕ ПРЕДЫДУЩИЙ МОДУЛЬ")
            return
        if state != "available":
            audio.play("deny")
            return
        if sv.pay_xp(self.pid, R.module_xp(self.pid, ident), use_free):
            sv.set_researched(self.pid, ident)
            sv.write()
            audio.play("power")
            self.flash[(self.row, self.col)] = 0.5
            self.say("ИЗУЧЕНО! ТЕПЕРЬ МОДУЛЬ МОЖНО КУПИТЬ")
        else:
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО ОПЫТА")

    def research_plane(self, use_free):
        sv = self.app.save
        _, cid = self.selected()
        req = dict(R.children(self.pid))[cid]
        if sv.plane_researched(cid):
            audio.play("deny")
            return
        if not sv.researched(self.pid, req):
            audio.play("deny")
            self.say(f"НУЖЕН МОДУЛЬ: {module_label(self.pid, req).upper()}"[:44])
            return
        if sv.pay_xp(self.pid, R.TREE[cid]["xp"], use_free):
            sv.set_plane_researched(cid)
            sv.write()
            audio.play("power")
            self.say(f"{data.PLANE_BY_ID[cid]['short']} ИЗУЧЕН! КУПИТЕ ЕГО В АНГАРЕ")
        else:
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО ОПЫТА")

    def convert(self):
        sv = self.app.save
        if not sv.elite(self.pid):
            audio.play("deny")
            self.say("ПЕРЕВОД ОПЫТА - ТОЛЬКО С ЭЛИТНЫХ")
            return
        n = min(sv.plane_xp(self.pid), R.CONVERT_CHUNK)
        if n <= 0:
            audio.play("deny")
            self.say("НЕТ ОПЫТА ДЛЯ ПЕРЕВОДА")
            return
        if sv.spend(n * R.CONVERT_RATE):
            sv.pay_xp(self.pid, n)
            sv.d["free_xp"] += n
            sv.write()
            audio.play("buy")
            self.say(f"ПЕРЕВЕДЕНО {n} ОПЫТА В СВОБОДНЫЙ")
        else:
            audio.play("deny")
            self.say("НЕДОСТАТОЧНО МОНЕТ")

    def back(self):
        audio.play("click")
        if self.back_to:
            self.app.switch(self.back_to(self.app))
        else:
            from .menu import MainMenu
            self.app.switch(MainMenu(self.app, 2))

    def update(self, dt, inp):
        self.msg_t -= dt
        for k in list(self.flash):
            self.flash[k] -= dt
        nrows = len(R.SLOTS) + (1 if self.kids() else 0)
        if inp.pressed("up"):
            self.row = (self.row - 1) % nrows
            self.clamp()
            audio.play("move")
        if inp.pressed("down"):
            self.row = (self.row + 1) % nrows
            self.clamp()
            audio.play("move")
        if inp.pressed("left"):
            self.col -= 1
            self.clamp()
            audio.play("move")
        if inp.pressed("right"):
            self.col += 1
            self.clamp()
            audio.play("move")
        if inp.pressed("tab_l"):
            self.switch_plane(-1)
        if inp.pressed("tab_r"):
            self.switch_plane(1)
        k = self.hit.at(inp.mouse)
        if k is not None and inp.mouse_moved and isinstance(k, tuple):
            self.row, self.col = k
        if inp.click and k is not None:
            if isinstance(k, tuple):
                if (self.row, self.col) == k:
                    self.primary()
                self.row, self.col = k
            elif k == "primary":
                self.primary()
            elif k == "secondary":
                self.secondary()
            elif k == "convert":
                self.convert()
            elif k == "prev":
                self.switch_plane(-1)
            elif k == "next":
                self.switch_plane(1)
            elif k == "tree":
                audio.play("click")
                self.app.switch(ResearchScene(self.app, self.pid, self.back_to))
            elif k == "back":
                self.back()
        if inp.pressed("confirm"):
            self.primary()
        if inp.pressed("alt"):
            self.secondary()
        if inp.pressed("back"):
            self.back()

    # --- отрисовка ---
    def draw(self, s):
        sv = self.app.save
        pid = self.pid
        p = data.PLANE_BY_ID[pid]
        s.blit(hangar_bg(), (0, 0))
        top_bar(s, "МОДУЛИ", sv)
        self.hit.clear()
        # переключатель самолёта
        hr = pygame.Rect(6, 28, 412, 22)
        ui.panel(s, hr, "dark", rivets=False)
        for key, x, t in (("prev", hr.left + 3, "<"), ("next", hr.right - 25, ">")):
            ui.button(s, (x, hr.top + 3, 22, 16), t, "normal")
            self.hit.add((x, hr.top + 3, 22, 16), key)
        n_res = sum(1 for m in R.all_modules() if sv.researched(pid, m))
        n_all = len(R.all_modules())
        title = f"{p['short']}  ·  ЭПОХА {R.COLS[R.TREE[pid]['col']]}  ·  ИЗУЧЕНО {n_res}/{n_all}"
        if sv.elite(pid):
            title += "  ·  ЭЛИТНЫЙ"
        font.FONT.draw(s, title, hr.centerx, hr.top + 8, ui.YELLOW, align="center")
        # сетка модулей
        for i, slot in enumerate(R.SLOTS):
            lr = pygame.Rect(GRID_X, GRID_Y + i * ROW_H, LABEL_W, CELL_H)
            ui.panel(s, lr, "sel" if i == self.row else "olive", rivets=False)
            s.blit(icon(slot["icon"]), (lr.left + 3, lr.top + 3))
            font.FONT.draw(s, slot["name"].upper()[:11], lr.left + 3, lr.top + 21, ui.YELLOW if i == self.row
                           else ui.WHITE)
            for k in range(R.steps(slot["id"])):
                m = R.mid(slot["id"], k)
                r = cell_rect(i, k)
                if k > 0:
                    st_prev = module_state(sv, pid, m)
                    col = (120, 170, 90) if st_prev in ("installed", "bought", "researched") else (90, 92, 86)
                    pygame.draw.line(s, col, (r.left - CELL_GAP, r.centery), (r.left - 1, r.centery), 2)
                self.draw_cell(s, sv, pid, m, r, (i, k) == (self.row, self.col), self.flash.get((i, k), 0))
                self.hit.add(r, (i, k))
            if slot["id"] == "gun":
                # перекрёстное требование: тяжёлое вооружение ← усиленное крыло
                req_slot, req_step = R.parse(R.CROSS_REQ["gun3"])
                a = cell_rect(R.SLOTS.index(R.SLOT_BY_ID[req_slot]), req_step)
                b = cell_rect(i, 3)
                ok = sv.researched(pid, R.CROSS_REQ["gun3"])
                col = (120, 170, 90) if ok else (90, 92, 86)
                x = b.centerx
                pygame.draw.line(s, col, (a.right, a.centery), (x, a.centery), 1)
                pygame.draw.line(s, col, (x, a.centery), (x, b.bottom + 1), 1)
                pygame.draw.polygon(s, col, [(x - 2, b.bottom + 4), (x + 2, b.bottom + 4), (x, b.bottom + 1)])
        # следующие самолёты
        ky = GRID_Y + len(R.SLOTS) * ROW_H + 4
        kr = pygame.Rect(GRID_X, ky, 412, H - 20 - ky)
        ui.panel(s, kr, "dark", rivets=False)
        font.FONT.draw(s, "СЛЕДУЮЩИЕ САМОЛЁТЫ", kr.left + 6, kr.top + 5, ui.GREY)
        kids = self.kids()
        if not kids:
            font.FONT.draw(s, "ВЕРШИНА ВЕТКИ", kr.left + 6, kr.top + 22, ui.DGREY)
        for j, (cid, req) in enumerate(kids):
            r = pygame.Rect(kr.left + 6 + j * 136, kr.top + 15, 130, kr.height - 19)
            sel = self.row == len(R.SLOTS) and self.col == j
            self.draw_kid(s, sv, pid, cid, req, r, sel)
            self.hit.add(r, (len(R.SLOTS), j))
        self.draw_details(s, sv, pid)
        if self.msg_t > 0:
            ui.panel(s, (GRID_X + 60, 260, 300, 18), "red", rivets=False)
            font.FONT.draw(s, self.msg, GRID_X + 210, 266, ui.WHITE, align="center")
        bottom_hint(s, "СТРЕЛКИ - МОДУЛЬ  ENTER - ИЗУЧИТЬ/КУПИТЬ  TAB - СО СВОБОДНЫМ ОПЫТОМ  Q/E - САМОЛЁТ")

    def draw_cell(self, s, sv, pid, m, r, sel, flash):
        state = module_state(sv, pid, m)
        style = {"installed": "olive", "bought": "olive", "researched": "steel", "available": "dark",
                 "locked": "dark"}[state]
        ui.panel(s, r, "sel" if sel else style, rivets=False)
        if state == "installed":
            s.fill(ui.GREEN, (r.left, r.top, 2, r.height))
        elif state == "researched":
            s.fill(ui.BLUE, (r.left, r.top, 2, r.height))
        elif state == "available":
            pygame.draw.rect(s, ui.YELLOW, r, 1)
        if sel:
            pygame.draw.rect(s, ui.YELLOW, r.inflate(2, 2), 1)
        if flash > 0:
            ov = pygame.Surface(r.size, pygame.SRCALPHA)
            ov.fill((255, 240, 160, int(160 * flash / 0.5)))
            s.blit(ov, r.topleft)
        name = module_label(pid, m)
        lines = font.FONT.wrap(name, r.width - 8)[:2]
        col = ui.DGREY if state == "locked" else (ui.YELLOW if sel else ui.WHITE)
        for li, ln in enumerate(lines):
            font.FONT.draw(s, ln, r.left + 4, r.top + 3 + li * 8, col)
        y = r.bottom - 9
        if state == "installed":
            font.FONT.draw(s, "СТОИТ", r.left + 4, y, ui.GREEN)
        elif state == "bought":
            font.FONT.draw(s, "КУПЛЕН", r.left + 4, y, ui.GREY)
        elif state == "researched":
            cost = R.module_price(pid, m)
            ui.coins(s, r.left + 6, y, cost, ui.YELLOW if sv.coins >= cost else ui.RED)
        else:
            cost = R.module_xp(pid, m)
            ok = state == "available" and sv.plane_xp(pid) >= cost
            draw_xp(s, r.left + 6, y, cost, ui.BLUE if ok else (ui.DGREY if state == "locked" else ui.RED))

    def draw_kid(self, s, sv, pid, cid, req, r, sel):
        c = data.PLANE_BY_ID[cid]
        done = sv.plane_researched(cid)
        ready = sv.researched(pid, req)
        ui.panel(s, r, "sel" if sel else ("olive" if done else "dark"), rivets=False)
        if sel:
            pygame.draw.rect(s, ui.YELLOW, r.inflate(2, 2), 1)
        elif ready and not done:
            pygame.draw.rect(s, ui.YELLOW, r, 1)
        mini_plane(s, cid, r.right - 16, r.centery)
        font.FONT.draw(s, c["short"], r.left + 5, r.top + 4, ui.YELLOW if sel else ui.WHITE)
        if done:
            font.FONT.draw(s, "ИЗУЧЕН", r.left + 5, r.top + 15, ui.GREEN)
        else:
            txt = "ДОСТУПЕН" if ready else module_label(pid, req)
            while font.FONT.size(txt)[0] > r.width - 36:
                txt = txt[:-1]
            font.FONT.draw(s, txt, r.left + 5, r.top + 15, ui.GREEN if ready else ui.RED)
            cost = R.TREE[cid]["xp"]
            draw_xp(s, r.left + 7, r.top + 26, cost, ui.BLUE if ready and sv.plane_xp(pid) >= cost else ui.DGREY)

    def draw_details(self, s, sv, pid):
        dr = pygame.Rect(424, 28, W - 430, 222)
        ui.panel(s, dr, "dark")
        it = self.selected()
        x, y = dr.left + 8, dr.top + 8
        b1 = b2 = None
        if it and it[0] == "module":
            m = it[1]
            slot, step = R.parse(m)
            sd = R.SLOT_BY_ID[slot]
            state = module_state(sv, pid, m)
            font.FONT.draw(s, sd["name"].upper() + ("  · СТОКОВЫЙ" if step == 0 else f"  · ШАГ {step}"), x, y,
                           ui.GREY)
            y += 12
            for ln in font.FONT.wrap(module_label(pid, m), dr.width - 16)[:2]:
                if font.BIG.size(ln)[0] <= dr.width - 16:
                    font.BIG.draw(s, ln, x, y, ui.YELLOW)
                else:
                    font.FONT.draw(s, ln, x, y + 4, ui.YELLOW)
                y += 17
            y += font.FONT.draw_wrapped(s, sd["desc"], x, y, dr.width - 16, ui.GREY, gap=9) + 4
            font.FONT.draw(s, "С ЭТИМ МОДУЛЕМ:", x, y, ui.WHITE)
            y += 11
            cur = sv.installed(pid)[slot]
            for ln_new, ln_cur in zip(R.effect_lines(slot, step), R.effect_lines(slot, cur)):
                better = step > cur
                font.FONT.draw(s, ln_new, x + 6, y, ui.GREEN if better else (ui.WHITE if step == cur else ui.GREY))
                y += 10
            reqs = [r for r in R.requirements(m) if not sv.researched(pid, r)]
            if reqs:
                y += 2
                txt = "НУЖНО ИЗУЧИТЬ: " + ", ".join(module_label(pid, r) for r in reqs)
                y += font.FONT.draw_wrapped(s, txt, x, y, dr.width - 16, ui.RED, gap=9)
            xp_cost = R.module_xp(pid, m)
            price = R.module_price(pid, m)
            if state in ("available", "locked"):
                ok = state == "available" and sv.can_pay_xp(pid, xp_cost)
                okf = state == "available" and sv.can_pay_xp(pid, xp_cost, True)
                b1 = (f"ИЗУЧИТЬ {fmt_money(xp_cost)}", "active" if ok else "disabled", "xp")
                b2 = ("+ СВОБОДНЫЙ ОПЫТ", "normal" if okf and not ok else "disabled", "fxp")
                font.FONT.draw(s, "ЗАТЕМ ПОКУПКА:", x, dr.bottom - 52, ui.GREY)
                ui.coins(s, dr.right - 8, dr.bottom - 52, price, align="right")
            elif state == "researched":
                b1 = (f"КУПИТЬ {fmt_money(price)}", "active" if sv.coins >= price else "disabled", "coin")
            else:
                b1 = ("УСТАНОВЛЕН" if state == "installed" else "КУПЛЕН", "disabled", None)
        elif it and it[0] == "plane":
            cid = it[1]
            c = data.PLANE_BY_ID[cid]
            req = dict(R.children(pid))[cid]
            font.FONT.draw(s, "СЛЕДУЮЩИЙ САМОЛЁТ", x, y, ui.GREY)
            font.BIG.draw(s, c["short"], x, y + 12, ui.YELLOW)
            font.FONT.draw(s, c["name"], x, y + 32, ui.WHITE)
            y += 46
            y += font.FONT.draw_wrapped(s, c["desc"], x, y, dr.width - 16, ui.GREY, gap=9) + 4
            ready = sv.researched(pid, req)
            y += font.FONT.draw_wrapped(s, f"ТРЕБУЕТСЯ: «{module_label(pid, req)}»", x, y, dr.width - 16,
                                        ui.GREEN if ready else ui.RED, gap=9)
            cost = R.TREE[cid]["xp"]
            if sv.plane_researched(cid):
                b1 = ("В АНГАР", "normal", None)
            else:
                ok = ready and sv.can_pay_xp(pid, cost)
                okf = ready and sv.can_pay_xp(pid, cost, True)
                b1 = (f"ИЗУЧИТЬ {fmt_money(cost)}", "active" if ok else "disabled", "xp")
                b2 = ("+ СВОБОДНЫЙ ОПЫТ", "normal" if okf and not ok else "disabled", "fxp")
                font.FONT.draw(s, "ЗАТЕМ ПОКУПКА:", x, dr.bottom - 52, ui.GREY)
                ui.coins(s, dr.right - 8, dr.bottom - 52, c["price"], align="right")
        if b1:
            br = pygame.Rect(dr.left + 6, dr.bottom - 40, dr.width - 12, 16)
            ui.button(s, br, *b1[:2], icon=b1[2])
            self.hit.add(br, "primary")
        if b2:
            br = pygame.Rect(dr.left + 6, dr.bottom - 21, dr.width - 12, 16)
            ui.button(s, br, *b2[:2], icon=b2[2])
            self.hit.add(br, "secondary")
        # опыт и итог
        xr = pygame.Rect(424, 254, W - 430, H - 274)
        ui.panel(s, xr, "dark")
        draw_xp(s, xr.left + 10, xr.top + 8, sv.plane_xp(pid))
        font.FONT.draw(s, "ОПЫТ САМОЛЁТА", xr.right - 8, xr.top + 8, ui.GREY, align="right")
        draw_xp(s, xr.left + 10, xr.top + 21, sv.free_xp, ui.GREEN, kind="fxp")
        font.FONT.draw(s, "СВОБОДНЫЙ", xr.right - 8, xr.top + 21, ui.GREY, align="right")
        lo = Loadout(sv, pid)
        font.FONT.draw(s, f"УРОН {lo.dmg:.1f}  ТЕМП {lo.rof:.1f}  БРОНЯ {int(lo.max_hp)}", xr.left + 8, xr.top + 34,
                       ui.WHITE)
        if sv.elite(pid):
            n = min(sv.plane_xp(pid), R.CONVERT_CHUNK)
            br = pygame.Rect(xr.left + 6, xr.bottom - 21, xr.width - 12, 16)
            ui.button(s, br, f"В СВОБОДНЫЙ {n} ЗА {fmt_money(n * R.CONVERT_RATE)}",
                      "normal" if n and sv.coins >= n * R.CONVERT_RATE else "disabled", icon="fxp")
            self.hit.add(br, "convert")
        else:
            br = pygame.Rect(xr.left + 6, xr.bottom - 21, xr.width - 12, 16)
            ui.button(s, br, "ДЕРЕВО ИССЛЕДОВАНИЙ", "normal", icon="map")
            self.hit.add(br, "tree")
