"""Процедурный рендер пиксельных самолётов (вид сверху).

Каждый самолёт описан параметрически (фюзеляж, крыло, хвост, моторы,
фонарь, окраска, опознавательные знаки). Рендер строит карту материалов
с атрибутами (размах/хорда/нормаль) и затем раскрашивает её с учётом
освещения, камуфляжа, панелей, закопчённости и знаков отличия.
"""
import math
import pygame

from ..util import shade, mix, hash2, vnoise, clamp

OUTLINE = (18, 20, 24)
GLASS = (46, 70, 104)
GLASS_HI = (190, 220, 240)

# Материалы
M_WING, M_FUSE, M_TAIL, M_NAC, M_GLASS, M_FIN = 1, 2, 3, 4, 5, 6


def _interp(profile, t):
    if t <= profile[0][0]:
        return profile[0][1]
    for (t0, v0), (t1, v1) in zip(profile, profile[1:]):
        if t0 <= t <= t1:
            k = (t - t0) / (t1 - t0) if t1 > t0 else 0
            return v0 + (v1 - v0) * k
    return profile[-1][1]


def _surface_shape(p, s):
    """Возвращает (передняя кромка, хорда) для относительного размаха s∈[0,1]."""
    shape = p.get("shape", "tapered")
    root, tip, sweep = p["root"], p["tip"], p.get("sweep", 0.0)
    taper = root + (tip - root) * s
    if shape == "elliptic":
        chord = max(1.2, root * math.sqrt(max(0.0, 1.0 - s ** 2.2)))
        le = (root - chord) * 0.32 + sweep * s
    elif shape == "rounded":
        k = math.sqrt(max(0.0, 1.0 - s ** 6))
        chord = max(1.2, taper * k)
        le = sweep * s + (taper - chord) * 0.5
    elif shape == "delta":
        chord = max(1.0, taper)
        le = sweep * s
    else:  # tapered / straight
        k = 1.0 if s < 0.9 else math.sqrt(max(0.0, 1.0 - ((s - 0.9) / 0.1) ** 2) * 0.6 + 0.4)
        chord = max(1.0, taper * k)
        le = sweep * s + (taper - chord) * 0.4
    return p["y"] + le, chord


class PlaneSprite:
    """Набор кадров одного самолёта: крен × анимация винта, вспышка, тень."""

    def __init__(self):
        self.frames = {}
        self.flash = {}
        self.shadow = None
        self.w = self.h = 0
        self.guns = []
        self.exhaust = []
        self.engines = []

    def get(self, bank=0, frame=0):
        fr = self.frames[bank]
        return fr[frame % len(fr)]


def _star(dx, dy, r):
    a = math.atan2(dy, dx) + math.pi / 2
    rr = math.hypot(dx, dy)
    k = (math.cos(5 * a) + 1) / 2
    return rr <= r * (0.45 + 0.55 * k ** 2.5)


def _mark_color(kind, dx, dy, r):
    d = math.hypot(dx, dy)
    if kind == "raf":
        if d > r:
            return None
        if d <= r * 0.42:
            return (178, 34, 34)
        if d <= r * 0.62 and r > 3:
            return (225, 225, 215)
        return (36, 48, 110)
    if kind == "usaf":
        if d > r:
            return None
        if _star(dx, dy, r * 0.95):
            return (238, 238, 238)
        return (28, 40, 100)
    if kind == "vvs":
        if _star(dx, dy, r + 0.4):
            if not _star(dx, dy, r - 0.6):
                return (240, 230, 220)
            return (196, 28, 28)
        return None
    if kind == "cross":
        arm = r
        w = max(0.6, r * 0.32)
        ax, ay = abs(dx), abs(dy)
        if (ax <= w and ay <= arm) or (ay <= w and ax <= arm):
            return (20, 20, 22)
        w2 = w + 0.9
        if (ax <= w2 and ay <= arm + 0.5) or (ay <= w2 and ax <= arm + 0.5):
            return (235, 235, 235)
        return None
    return None


def _camo_pick(spec, x, y, mat, attrs):
    camo = spec.get("camo")
    seed = spec.get("seed", 3)
    if not camo or mat in (M_GLASS,):
        return False
    sc = spec.get("camo_scale", 1.0)
    if camo == "blotch":
        return vnoise(x * 0.2 / sc, y * 0.2 / sc, seed) + vnoise(x * 0.5, y * 0.5, seed + 9) * 0.25 > 0.68
    if camo == "splinter":
        a = math.floor((x * 0.8 + y * 1.4) / (5.5 * sc))
        b = math.floor((x * 1.3 - y * 0.6) / (6.5 * sc))
        return hash2(int(a), int(b), seed) > 0.5
    if camo == "mottle":
        if mat == M_WING and attrs[1] < 0.7:
            return vnoise(x * 0.25, y * 0.25, seed) > 0.62
        return hash2(int(x // 2), int(y // 2), seed) > 0.62
    if camo == "wave":
        return math.sin(x * 0.42 + vnoise(x * 0.1, y * 0.1, seed) * 6 + y * 0.18) > 0.25
    if camo == "winter":
        return vnoise(x * 0.3, y * 0.3, seed) > 0.42
    return False


def render(spec, flip=False):
    """Строит PlaneSprite по описанию spec. flip=True — носом вниз (враги)."""
    L = spec["len"]
    wing = spec["wing"]
    tail = spec.get("tail")
    engines = spec.get("engines", [])
    prop = spec.get("prop", {"r": 5, "blades": 3})
    half = wing["span"]
    hs = half
    if tail:
        hs = max(hs, tail["span"])
    for e in engines:
        hs = max(hs, e["x"] + e["hw"] + 1, e["x"] + prop.get("r", 4))
    if not spec.get("jet"):
        hs = max(hs, prop.get("r", 4) + 1)
    margin = 2
    w = int(2 * math.ceil(hs) + 1 + 2 * margin)
    h = int(L + 2 * margin + 3)
    cx = w // 2
    oy = margin + 2

    sprite = PlaneSprite()
    sprite.w, sprite.h = w, h
    sprite.engines = []

    banks = spec.get("banks", (-1, 0, 1))
    for bank in banks:
        kx = 1.0 - 0.16 * abs(bank)
        grid = [[None] * w for _ in range(h)]

        def put(x, y, mat, a, b, prio, ex=0.0):
            if 0 <= x < w and 0 <= y < h:
                cur = grid[y][x]
                if cur is None or cur[3] <= prio:
                    grid[y][x] = (mat, a, b, prio, ex)

        # Хвостовое оперение
        if tail:
            th = tail["span"] * kx
            for y in range(h):
                py = y - oy + 0.5
                for x in range(w):
                    dx = x - cx
                    s = abs(dx) / max(0.5, th)
                    if s > 1:
                        continue
                    le, ch = _surface_shape(tail, s)
                    if le <= py < le + ch:
                        put(x, y, M_TAIL, s, (py - le) / ch, 1, ch)
        # Крыло
        hk = half * kx
        for y in range(h):
            py = y - oy + 0.5
            for x in range(w):
                dx = x - cx
                s = abs(dx) / hk
                if s > 1:
                    continue
                le, ch = _surface_shape(wing, s)
                if le <= py < le + ch:
                    put(x, y, M_WING, s, (py - le) / ch, 2, ch)
        # Моторные гондолы / балки
        for e in engines:
            for sgn in (-1, 1):
                ex = cx + sgn * e["x"] * kx
                for y in range(h):
                    q = y - oy + 0.5 - e["y"]
                    if q < 0 or q > e["len"]:
                        continue
                    t = q / e["len"]
                    hw = e["hw"] * min(1.0, (q + 0.6) / 2.4)
                    if t > e.get("taper_from", 0.7):
                        k = (t - e.get("taper_from", 0.7)) / (1 - e.get("taper_from", 0.7))
                        hw *= 1 - 0.6 * k
                    for x in range(w):
                        dx = x - ex
                        if abs(dx) <= hw:
                            put(x, y, M_NAC, dx / (hw + 0.5), t, 3, hw)
        # Фюзеляж
        prof = spec["fuse"]
        for y in range(h):
            py = y - oy + 0.5
            t = py / L
            if t < 0 or t > 1:
                continue
            hw = _interp(prof, t)
            if hw <= 0.05:
                continue
            for x in range(w):
                dx = x - cx
                if abs(dx) <= hw:
                    put(x, y, M_FUSE, dx / (hw + 0.5), t, 4, hw)
        # Кили (вид сверху — тонкие линии)
        for fin in spec.get("fins", []):
            fx, y0, y1 = fin
            for sgn in ((-1, 1) if fx else (1,)):
                xx = int(round(cx + sgn * fx * kx))
                for y in range(int(oy + y0), int(oy + y1)):
                    put(xx, y, M_FIN, (y - oy - y0) / max(1, (y1 - y0)), 0, 6)
        # Фонарь кабины
        for c in spec.get("canopy", []):
            cyy, clen, chw = c
            for y in range(h):
                py = y - oy + 0.5
                q = (py - (cyy + clen / 2)) / (clen / 2)
                if abs(q) > 1:
                    continue
                for x in range(w):
                    dx = x - cx
                    r = q * q + (dx / (chw + 0.5)) ** 2
                    if r <= 1.0:
                        put(x, y, M_GLASS, dx / (chw + 0.5), (q + 1) / 2, 7)
        # Стеклянные турели / блистеры
        for gx, gy, gr in spec.get("glass", []):
            for sgn in ((-1, 1) if gx else (1,)):
                for y in range(h):
                    for x in range(w):
                        dx = x - (cx + sgn * gx * kx)
                        dy = y - oy + 0.5 - gy
                        if dx * dx + dy * dy <= gr * gr:
                            put(x, y, M_GLASS, dx / (gr + .5), (dy / gr + 1) / 2, 8)

        if flip:
            grid = grid[::-1]

        # --- раскраска ---
        col = spec["col"]
        col2 = spec.get("col2", shade(col, 0.8))
        pixels = [[None] * w for _ in range(h)]
        nose_col = spec.get("nose")
        nose_t = spec.get("nose_t", 0.1)
        band = spec.get("band")
        band_t = spec.get("band_t", 0.8)
        tipcol = spec.get("wingtip")
        inv = spec.get("invasion", False)
        lod = spec.get("lod", 1)
        panel_px = 6 * lod if L < 60 else 8 * lod
        big = L >= 44 * lod or lod >= 2
        tcol = spec.get("tail_col")
        eng_x = [(cx + sg * e["x"] * kx, e["y"], e["len"], e["hw"]) for e in engines for sg in (-1, 1)]
        for y in range(h):
            sy = (h - 1 - y) if flip else y  # координата в «носом вверх»
            pyy = sy - oy + 0.5
            tt = pyy / L
            fhw = _interp(prof, tt) if 0 <= tt <= 1 else 0.0
            for x in range(w):
                g = grid[y][x]
                if g is None:
                    continue
                mat, a, b, _, ex = g
                dx = x - cx
                base = col
                if _camo_pick(spec, x / lod if lod > 1 else x, sy / lod if lod > 1 else sy, mat, (a, b)):
                    base = col2
                if mat == M_FUSE and nose_col is not None and b < nose_t:
                    base = nose_col
                    if spec.get("nose_pattern") == "checker":
                        if ((x + sy) // (2 * lod)) % 2:
                            base = spec.get("nose2", (20, 20, 20))
                if mat == M_NAC and nose_col is not None and b < 0.16 and spec.get("nose_engines"):
                    base = nose_col
                if mat == M_FUSE and band is not None and abs(b - band_t) < 0.035:
                    base = band
                if mat == M_WING and tipcol is not None and a > 0.86:
                    base = tipcol
                if tcol is not None and (mat == M_TAIL or (mat == M_FUSE and b > 0.86)):
                    base = tcol
                if inv and mat == M_WING and 0.3 < a < 0.58:
                    k = int((a - 0.3) / 0.056)
                    base = (232, 232, 228) if k % 2 == 0 else (24, 24, 24)
                if inv and mat == M_FUSE and 0.72 < b < 0.86:
                    k = int((b - 0.72) / 0.028)
                    base = (232, 232, 228) if k % 2 == 0 else (24, 24, 24)

                f = 1.0
                hsh = hash2(x, sy, 29)
                if mat in (M_FUSE, M_NAC):
                    # цилиндр, освещённый сверху-слева: блик, полутон, рефлекс у края
                    n = a
                    f = 1.02 - 0.3 * n
                    if -0.6 < n < -0.15:
                        f += 0.14
                    if -0.42 < n < -0.28 and (big or hsh > 0.4):
                        f += 0.12
                    if abs(n) > 0.8:
                        f -= 0.14
                    if n > 0.55:
                        f += 0.04  # отражённый свет снизу
                    if mat == M_FUSE:
                        for st in spec.get("panels", (0.32, 0.56)):
                            if abs(b - st) < 0.5 / L * lod:
                                f -= 0.1
                                if big and (x + sy) % (2 * lod) == 0:
                                    f += 0.14
                        if 0.1 < b < 0.3 and abs(n) > 0.5 and spec.get("exhaust", True):
                            if hsh > 0.35:
                                f *= 0.68
                    else:
                        if 0.12 < b < 0.32 and abs(n) > 0.45:
                            f *= 0.75
                        if abs(b - 0.18) < 0.6 / max(1, ex * 4) * lod:
                            f -= 0.12  # стык капота
                elif mat in (M_WING, M_TAIL):
                    ch = max(1.0, ex)
                    lp = b * ch  # пикселей от передней кромки
                    tp = (1 - b) * ch
                    if lp < lod:
                        f += 0.22
                    elif lp < 2.2 * lod:
                        f += 0.1
                    if tp < lod:
                        f -= 0.16
                    if ch >= 7 * lod and abs(b - 0.4) * ch < 0.5 * lod:
                        f -= 0.05  # лонжерон
                    span_px = a * (hk if mat == M_WING else max(1.0, (tail or {}).get("span", 4) * kx))
                    if b > 0.72:
                        if abs(b - 0.72) * ch < 0.55 * lod:
                            f -= 0.2  # шарнир рулей
                        elif mat == M_WING and a > 0.55:
                            f -= 0.08  # элерон
                        elif mat == M_WING and 0.12 < a < 0.5:
                            f -= 0.05  # закрылок
                        else:
                            f -= 0.08
                        if mat == M_WING and abs(a - 0.55) * hk < 0.5 * lod:
                            f -= 0.12
                    elif mat == M_WING and ch >= 5 * lod and (span_px % panel_px) < 0.9 * lod and a > 0.08:
                        f -= 0.06  # поперечные стыки обшивки
                        if big and (sy // lod) % 2 == 0:
                            f += 0.12  # заклёпки
                    if mat == M_WING:
                        kink = wing.get("kink")
                        if kink and abs(a - kink) < 0.5 / hk * lod:
                            f -= 0.12
                        # тень фюзеляжа у корня крыла (свет сверху-слева)
                        gap = abs(dx) - fhw
                        if gap < 2.4 * lod:
                            k = 1 - max(0.0, gap) / (2.4 * lod)
                            f -= (0.16 + (0.1 if dx > 0 else 0.0)) * k
                        for ex_, ey, el, ehw in eng_x:
                            gx = abs(x - ex_) - ehw
                            if gx < 1.8 * lod and ey <= pyy <= ey + el + 3 * lod:
                                f -= 0.12 * (1 - max(0.0, gx) / (1.8 * lod))
                            elif abs(x - ex_) < ehw * 0.5 and pyy > ey + el and hsh > 0.45:
                                f -= 0.1  # копоть выхлопа на крыле
                    if a > 0.93:
                        f -= 0.08
                    if lp < 3 * lod and hsh > 0.94:
                        f += 0.2  # сколы краски на кромке
                    side = -1 if dx < 0 else 1
                    f += -0.06 * side
                    f += -0.14 * bank * side
                elif mat == M_FIN:
                    f = 0.72 if a < 0.8 else 0.56
                    base = tcol or col
                # общий градиент сверху вниз
                f += 0.05 * (0.5 - y / h)
                f = round(f / 0.06) * 0.06
                c = shade(base, f)
                if mat == M_GLASS:
                    n = a
                    c = GLASS
                    if n < -0.1 and b < 0.5:
                        c = shade(GLASS, 1.3)
                    if n > 0.35:
                        c = shade(GLASS, 0.72)
                    if -0.62 < n < -0.2 and 0.12 < b < 0.5:
                        c = GLASS_HI
                    clen = spec.get("canopy", [(0, 5, 1)])[0][1]
                    if spec.get("frames", True):
                        if clen >= 8 * lod and (abs(b - 0.34) < 0.05 or abs(b - 0.68) < 0.05):
                            c = shade(col, 0.72)
                        elif clen < 8 * lod and abs(b - 0.42) < 0.07 and abs(n) < 0.5:
                            c = shade(col, 0.8)
                pixels[y][x] = c

        # Знаки отличия
        mark = spec.get("mark")
        mr = spec.get("mark_r", 2.4)
        if mark:
            mu = spec.get("mark_u", 0.62)
            for sgn in (-1, 1):
                if mark == "usaf" and sgn == 1 and not spec.get("mark_both"):
                    continue
                mxx = cx + sgn * mu * hk
                le, ch = _surface_shape(wing, mu)
                myy = le + ch * 0.45
                if flip:
                    myy = (h - 1 - (oy + myy)) + 0.5
                else:
                    myy = oy + myy
                for y in range(int(myy - mr - 2), int(myy + mr + 3)):
                    for x in range(int(mxx - mr - 2), int(mxx + mr + 3)):
                        if not (0 <= x < w and 0 <= y < h):
                            continue
                        g = grid[y][x]
                        if g is None or g[0] not in (M_WING,):
                            continue
                        mc = _mark_color(mark, x + 0.5 - mxx, y + 0.5 - myy, mr)
                        if mc:
                            # знак лежит на обшивке: наследует её светотень
                            ff = 1.0 - 0.1 * bank * sgn + (0.06 if sgn < 0 else -0.04)
                            pixels[y][x] = shade(mc, ff)
            # Знак на фюзеляже / киле для крупных
            if spec.get("fuse_mark"):
                fy = spec["fuse_mark"]
                yy = (h - 1 - (oy + fy)) if flip else oy + fy
                fr = 1.9 * lod
                for y in range(int(yy - fr - 1), int(yy + fr + 2)):
                    for x in range(int(cx - fr - 1), int(cx + fr + 2)):
                        g = grid[y][x] if 0 <= y < h and 0 <= x < w else None
                        if g is None or g[0] != M_FUSE:
                            continue
                        mc = _mark_color(mark, x - cx, y - yy, fr)
                        if mc:
                            pixels[y][x] = mc

        # Контур «sel-out»: тёмный, но окрашенный в цвет соседа; снизу-справа — плотнее
        out = [[None] * w for _ in range(h)]
        for y in range(h):
            for x in range(w):
                if pixels[y][x] is not None:
                    out[y][x] = pixels[y][x]
                    continue
                nb = None
                lit = False
                for ddx, ddy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                    xx, yy = x + ddx, y + ddy
                    if 0 <= xx < w and 0 <= yy < h and pixels[yy][xx] is not None:
                        nb = pixels[yy][xx]
                        lit = ddx > 0 or ddy > 0  # контур слева/сверху — освещённая сторона
                        break
                if nb is not None:
                    out[y][x] = mix(OUTLINE, shade(nb, 0.42), 0.38 if lit else 0.16)
        base_surf = _to_surface(out, w, h)

        # Винты (анимация)
        frames = []
        props = []
        if not spec.get("jet"):
            if spec.get("nose_prop", True):
                props.append((0.0, 0.0))
            if spec.get("engine_props", True):
                for e in engines:
                    if e.get("prop", True):
                        props.append((e["x"], e["y"]))
                        props.append((-e["x"], e["y"]))
        nfr = 4
        for fi in range(nfr):
            s = base_surf.copy()
            for px, pyy in props:
                hub_x = cx + px * kx
                hub_y = oy + pyy - 1
                if flip:
                    hub_y = h - 1 - hub_y
                _draw_prop(s, hub_x, hub_y, prop.get("r", 5), prop.get("blades", 3), fi,
                           spec.get("spinner", (40, 40, 40)), flip, spec.get("lod", 1))
            if spec.get("jet"):
                for e in (engines or [{"x": 0, "y": L - 1, "len": 1}]):
                    for sgn in ((-1, 1) if e["x"] else (1,)):
                        ex = cx + sgn * e["x"] * kx
                        ey = oy + e["y"] + e["len"]
                        if flip:
                            ey = h - 1 - ey
                        gl = [(255, 240, 160), (255, 190, 80), (255, 220, 120), (255, 160, 60)][fi]
                        s.set_at((int(ex), int(ey)), gl)
                        s.set_at((int(ex) + (1 if sgn > 0 else 0), int(ey)), shade(gl, 0.8))
            frames.append(s)
        sprite.frames[bank] = frames

        if bank == 0:
            fl = base_surf.copy()
            fl.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
            sprite.flash[0] = fl
            sh = base_surf.copy()
            sh.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
            sh.set_alpha(None)
            arr = pygame.Surface((w, h), pygame.SRCALPHA)
            arr.blit(sh, (0, 0))
            arr.fill((255, 255, 255, 80), special_flags=pygame.BLEND_RGBA_MULT)
            sprite.shadow = arr
            # орудийные точки: в координатах относительно центра спрайта
            guns = []
            for gu in spec.get("gun_u", (0.3, 0.45)):
                le, ch = _surface_shape(wing, gu)
                gy = oy + le - h / 2
                if flip:
                    gy = -gy
                guns.append((gu * half, gy))
                guns.append((-gu * half, gy))
            sprite.guns = guns
            sprite.nose = (0, (oy - h / 2) * (-1 if flip else 1))
            for e in engines:
                for sgn in (-1, 1):
                    ey = oy + e["y"] + 3 - h / 2
                    sprite.engines.append((sgn * e["x"], -ey if flip else ey))
            if not engines:
                sprite.engines.append((0, (oy + 3 - h / 2) * (-1 if flip else 1)))
    if 0 not in sprite.flash:
        sprite.flash[0] = sprite.frames[banks[0]][0]
    for b in (-1, 1):
        if b not in sprite.frames:
            sprite.frames[b] = sprite.frames[0]
    return sprite


def _draw_prop(s, hx, hy, r, blades, frame, spinner, flip, th=1):
    """Винт в проекции сверху: диск виден «с ребра» — полупрозрачная полоса,
    по которой бегут тёмные лопасти и светлые блики концов (4 кадра)."""
    hx = int(round(hx))
    hy = int(round(hy))
    w, h = s.get_size()
    rows = [hy + (k if not flip else -k) for k in range(th)]
    # диск: прозрачнее к концам
    for yy in rows:
        if not 0 <= yy < h:
            continue
        for x in range(hx - r, hx + r + 1):
            if 0 <= x < w:
                c = s.get_at((x, yy))
                e = abs(x - hx) / max(1, r)
                a = int(90 - 45 * e)
                nc = mix(c[:3], (214, 214, 206), a / 255) if c[3] else (206, 206, 198)
                s.set_at((x, yy), (*nc, max(c[3], a)))
    # лопасти — тёмные отрезки, концы — светлые блики
    for k in range(blades):
        ang = frame * (math.pi * 2 / 4 / blades) * 1.7 + k * math.pi * 2 / blades
        tip = int(round(math.cos(ang) * r))
        step = 1 if tip >= 0 else -1
        for yy in rows:
            if not 0 <= yy < h:
                continue
            for x in range(hx, hx + tip + step, step):
                if 0 <= x < w:
                    s.set_at((x, yy), (52, 50, 46, 220))
            tx = hx + tip
            if 0 <= tx < w and abs(tip) > r * 0.5:
                s.set_at((tx, yy), (236, 220, 120, 230))
    # кок винта
    for k in range(th):
        for dxx in range(-(th // 2), th // 2 + 1):
            yy = hy + (-k if not flip else k)
            if 0 <= hx + dxx < w and 0 <= yy < h:
                s.set_at((hx + dxx, yy), (*shade(spinner, 1.0 + 0.4 * (k == th - 1)), 255))
    ty = hy + (-th if not flip else th)
    if 0 <= ty < h and 0 <= hx < w:
        s.set_at((hx, ty), (*shade(spinner, 1.4), 255))


def _to_surface(pix, w, h):
    buf = bytearray(w * h * 4)
    i = 0
    for y in range(h):
        row = pix[y]
        for x in range(w):
            c = row[x]
            if c is not None:
                buf[i] = c[0]
                buf[i + 1] = c[1]
                buf[i + 2] = c[2]
                buf[i + 3] = 255
            i += 4
    surf = pygame.image.frombuffer(bytes(buf), (w, h), "RGBA")
    try:
        return surf.convert_alpha()
    except pygame.error:
        return surf.copy()


def scaled(sprite_surface, k):
    w, h = sprite_surface.get_size()
    return pygame.transform.scale(sprite_surface, (w * k, h * k))


def scale_spec(spec, k, lod=None):
    """Пропорционально масштабирует геометрию самолёта (уровни детализации).

    k — множитель размера; lod — множитель плотности деталей (по умолчанию = k
    для k≥2: панели, заклёпки и камуфляж считаются в «исходных» пикселях).
    """
    if k == 1 and not lod:
        return spec
    s = dict(spec)
    s["len"] = spec["len"] * k
    s["fuse"] = [(t, v * k) for t, v in spec["fuse"]]
    s["wing"] = _scale_surf(spec["wing"], k)
    if spec.get("tail"):
        s["tail"] = _scale_surf(spec["tail"], k)
    if spec.get("engines"):
        s["engines"] = [dict(e, x=e["x"] * k, y=e["y"] * k, len=e["len"] * k, hw=e["hw"] * k)
                        for e in spec["engines"]]
    if spec.get("fins"):
        s["fins"] = [(fx * k, y0 * k, y1 * k) for fx, y0, y1 in spec["fins"]]
    if spec.get("canopy"):
        s["canopy"] = [(a * k, b * k, c * k) for a, b, c in spec["canopy"]]
    if spec.get("glass"):
        s["glass"] = [(a * k, b * k, c * k) for a, b, c in spec["glass"]]
    p = dict(spec.get("prop", {"r": 5, "blades": 3}))
    p["r"] = max(2, int(round(p.get("r", 5) * k)))
    s["prop"] = p
    s["mark_r"] = spec.get("mark_r", 2.4) * k
    if spec.get("fuse_mark"):
        s["fuse_mark"] = spec["fuse_mark"] * k
    s["lod"] = lod if lod else (int(k) if k >= 2 else 1)
    return s


def _scale_surf(p, k):
    q = dict(p)
    for key in ("y", "root", "tip", "span", "sweep"):
        if key in q:
            q[key] = q[key] * k
    return q
