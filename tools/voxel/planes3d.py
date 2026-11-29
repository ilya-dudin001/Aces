"""Воксельные модели самолётов по тем же описаниям, что и спрайты (aces/gfx/plane_specs.py).

Геометрия строится в «пикселях спрайта» (1 px = 1 мировая единица) и
дискретизируется с шагом 1/K. Раскраска повторяет правила gfx/planes.py
(камуфляж, носы, полосы, законцовки, знаки), но без запечённого освещения:
свет в 3D даёт движок.
"""
import math

import numpy as np

from aces.gfx import planes as P
from aces.util import shade, mix, hash2

from .vox import Grid, Palette, GLASS

K = 1.5                    # вокселей на пиксель спрайта
VS = 1.0 / K               # размер вокселя в мировых единицах
UNDER = (176, 186, 194)    # «светлое брюхо», к нему подмешивается основной цвет
PROP_COL = (46, 44, 40)
TIP_COL = (226, 190, 40)


def _paint(spec, mat, a, b, X, PY, L):
    """Базовый цвет вокселя (логика gfx/planes.render без света)."""
    col = spec["col"]
    col2 = spec.get("col2", shade(col, 0.8))
    xs, ys = int(math.floor(X + 40)), int(math.floor(PY + 4))
    base = col
    if P._camo_pick(spec, xs, ys, mat, (a, b)):
        base = col2
    nose_col = spec.get("nose")
    if mat == P.M_FUSE and nose_col is not None and b < spec.get("nose_t", 0.1):
        base = nose_col
        if spec.get("nose_pattern") == "checker" and ((xs + ys) // 2) % 2:
            base = spec.get("nose2", (20, 20, 20))
    if mat == P.M_NAC and nose_col is not None and b < 0.16 and spec.get("nose_engines"):
        base = nose_col
    band = spec.get("band")
    if mat == P.M_FUSE and band is not None and abs(b - spec.get("band_t", 0.8)) < 0.035:
        base = band
    tip = spec.get("wingtip")
    if mat == P.M_WING and tip is not None and a > 0.86:
        base = tip
    tcol = spec.get("tail_col")
    if tcol is not None and (mat in (P.M_TAIL, P.M_FIN) or (mat == P.M_FUSE and b > 0.86)):
        base = tcol
    if spec.get("invasion"):
        if mat == P.M_WING and 0.3 < a < 0.58:
            base = (232, 232, 228) if int((a - 0.3) / 0.056) % 2 == 0 else (24, 24, 24)
        if mat == P.M_FUSE and 0.72 < b < 0.86:
            base = (232, 232, 228) if int((b - 0.72) / 0.028) % 2 == 0 else (24, 24, 24)
    if mat == P.M_FIN and tcol is None:
        base = col
    # нарисованные детали, не освещение: панели, рули, выхлоп
    if mat == P.M_FUSE:
        for st in spec.get("panels", (0.32, 0.56)):
            if abs(b - st) < 0.5 / L:
                base = shade(base, 0.86)
        if 0.1 < b < 0.3 and abs(a) > 0.55 and spec.get("exhaust", True) and hash2(xs, ys, 11) > 0.35:
            base = shade(base, 0.7)
    elif mat in (P.M_WING, P.M_TAIL) and 0.74 < b <= 0.8:
        base = shade(base, 0.84)
    return base


def build(spec):
    """Возвращает (grid, props): props — [(имя, grid, (x, y, z) центр втулки)]."""
    L = spec["len"]
    wing = spec["wing"]
    tail = spec.get("tail")
    engines = spec.get("engines", [])
    prop = spec.get("prop", {"r": 5, "blades": 3})
    prof = spec["fuse"]
    half = wing["span"]
    hs = half
    if tail:
        hs = max(hs, tail["span"])
    for e in engines:
        hs = max(hs, e["x"] + e["hw"] + 1)
    maxR = max(r for _, r in prof)
    zb = maxR + 0.4                       # высота оси фюзеляжа над «полом» сетки
    fin_h = maxR * 1.7
    pad = 1.5
    nx = int(math.ceil(2 * (hs + pad) * K))
    ny = int(math.ceil((L + 2 * pad + 2) * K))
    nz = int(math.ceil((2 * maxR + fin_h + 3) * K))
    # мировые координаты: x вправо, y вперёд (к носу), z вверх; пивот — середина длины на оси фюзеляжа
    origin = (-(hs + pad), -(L / 2 + pad), -zb)
    g = Grid(nx, ny, nz, VS, origin, Palette())
    mat = np.zeros((nx, ny, nz), dtype=np.int8)
    A = np.zeros((nx, ny, nz), dtype=np.float32)
    B = np.zeros((nx, ny, nz), dtype=np.float32)

    Xs = (np.arange(nx) + 0.5) * VS + origin[0]
    Ys = (np.arange(ny) + 0.5) * VS + origin[1]
    PYs = L / 2 - Ys                     # 0 у носа, L у хвоста (как в 2D-рендере)
    Zs = (np.arange(nz) + 0.5) * VS      # высота над «полом» сетки

    def fuse_at(t):
        hw = P._interp(prof, t) if 0 <= t <= 1 else 0.0
        return hw, hw * 0.92, zb + (maxR - hw) * 0.5

    def wing_z(s):
        return zb - maxR * 0.45 + s * half * 0.06

    def put(i, j, k, m, a, b, prio):
        if mat[i, j, k] == 0 or PRIO[mat[i, j, k]] <= prio:
            mat[i, j, k] = m
            A[i, j, k] = a
            B[i, j, k] = b

    PRIO = {0: -1, P.M_TAIL: 1, P.M_WING: 2, P.M_NAC: 3, P.M_FUSE: 4, P.M_FIN: 6, P.M_GLASS: 7}

    for j in range(ny):
        py = PYs[j]
        t = py / L
        hw, rz, zc = fuse_at(t)
        for i in range(nx):
            x = Xs[i]
            ax = abs(x)
            # крыло
            s = ax / half
            if s <= 1:
                le, ch = P._surface_shape(wing, s)
                if le <= py < le + ch:
                    b = (py - le) / ch
                    zw = wing_z(s)
                    tw = max(0.45, 1.15 - 0.65 * s) * (1 - 0.45 * max(0.0, (b - 0.3) / 0.7))
                    for k in range(nz):
                        if abs(Zs[k] - zw) <= tw / 2 + 0.17:
                            put(i, j, k, P.M_WING, s, b, 2)
            # горизонтальное оперение
            if tail:
                st = ax / tail["span"]
                if st <= 1:
                    le, ch = P._surface_shape(tail, st)
                    if le <= py < le + ch:
                        zt = zb + maxR * 0.1
                        for k in range(nz):
                            if abs(Zs[k] - zt) <= 0.34:
                                put(i, j, k, P.M_TAIL, st, (py - le) / ch, 1)
            # гондолы и балки
            for e in engines:
                for sgn in (-1, 1):
                    q = py - e["y"]
                    if q < 0 or q > e["len"]:
                        continue
                    tt = q / e["len"]
                    ehw = e["hw"] * min(1.0, (q + 0.6) / 2.4)
                    tf = e.get("taper_from", 0.7)
                    if tt > tf:
                        ehw *= 1 - 0.6 * (tt - tf) / (1 - tf)
                    dx = x - sgn * e["x"]
                    if abs(dx) > ehw + 0.2:
                        continue
                    z0 = wing_z(e["x"] / half)
                    for k in range(nz):
                        if (dx / (ehw + 0.2)) ** 2 + ((Zs[k] - z0) / (ehw * 0.9 + 0.2)) ** 2 <= 1:
                            put(i, j, k, P.M_NAC, dx / (ehw + 0.5), tt, 3)
            # фюзеляж
            if hw > 0.05 and ax <= hw + 0.2:
                for k in range(nz):
                    if (x / (hw + 0.2)) ** 2 + ((Zs[k] - zc) / (rz + 0.2)) ** 2 <= 1:
                        put(i, j, k, P.M_FUSE, x / (hw + 0.5), t, 4)
    # кили
    for fx, y0, y1 in spec.get("fins", []):
        for sgn in ((-1, 1) if fx else (1,)):
            for j in range(ny):
                py = PYs[j]
                if not (y0 <= py <= y1):
                    continue
                q = (py - y0) / max(1, y1 - y0)
                prof_q = min(1.0, q / 0.55) if q < 0.92 else max(0.0, 1 - (q - 0.92) / 0.08 * 0.7)
                hw, rz, zc = fuse_at(py / L)
                zbase = zc if not fx else zb + maxR * 0.1
                ztop = (zc + rz if not fx else zbase) + fin_h * prof_q
                for i in range(nx):
                    if abs(Xs[i] - sgn * fx) > 0.34:
                        continue
                    for k in range(nz):
                        if zbase <= Zs[k] <= ztop:
                            put(i, j, k, P.M_FIN, q, 0, 6)
    # фонари и блистеры
    glass_frames = {}
    for cyy, clen, chw in spec.get("canopy", []):
        pc = cyy + clen / 2
        for j in range(ny):
            q = (PYs[j] - pc) / (clen / 2)
            if abs(q) > 1:
                continue
            hw, rz, zc = fuse_at(PYs[j] / L)
            zt = zc + rz
            for i in range(nx):
                for k in range(nz):
                    if Zs[k] < zt - 0.8:
                        continue
                    r = q * q + (Xs[i] / (chw + 0.3)) ** 2 + ((Zs[k] - (zt - 0.3)) / (chw * 1.05)) ** 2
                    if r <= 1:
                        put(i, j, k, P.M_GLASS, 0, (q + 1) / 2, 7)
                        glass_frames[(i, j, k)] = (clen, (q + 1) / 2)
    for gx, gy, gr in spec.get("glass", []):
        for sgn in ((-1, 1) if gx else (1,)):
            hw, rz, zc = fuse_at(gy / L)
            for j in range(ny):
                for i in range(nx):
                    for k in range(nz):
                        d = (Xs[i] - sgn * gx) ** 2 + (PYs[j] - gy) ** 2 + (Zs[k] - zc) ** 2
                        if d <= (gr + 0.2) ** 2:
                            put(i, j, k, P.M_GLASS, 0, 0.5, 8)

    # --- раскраска ---
    col = spec["col"]
    under = mix(spec.get("under", col), UNDER, 0.6)
    occ = mat > 0
    above_empty = np.ones_like(occ)
    above_empty[:, :, :-1] = ~occ[:, :, 1:]
    for (i, j, k) in zip(*np.nonzero(occ)):
        m = int(mat[i, j, k])
        a, b = float(A[i, j, k]), float(B[i, j, k])
        x, py, z = Xs[i], PYs[j], Zs[k]
        if m == P.M_GLASS:
            clen, bb = glass_frames.get((i, j, k), (0, 0.5))
            framed = spec.get("frames", True) and (
                (clen >= 8 and (abs(bb - 0.34) < 0.07 or abs(bb - 0.68) < 0.07)) or
                (0 < clen < 8 and abs(bb - 0.42) < 0.09))
            if framed:
                g.v[i, j, k] = g.pal.get(shade(col, 0.72))
            else:
                g.v[i, j, k] = g.pal.get(P.GLASS, GLASS)
            continue
        c = _paint(spec, m, a, b, x, py, L)
        hw, rz, zc = fuse_at(py / L)
        if (m == P.M_FUSE and z < zc - rz * 0.35) or (m == P.M_WING and z < wing_z(a) - 0.05) \
                or (m == P.M_NAC and z < wing_z(0.3) - 0.6):
            c = mix(c, under, 0.75) if not spec.get("invasion") or c not in ((232, 232, 228), (24, 24, 24)) else c
        g.v[i, j, k] = g.pal.get(c)

    # знаки отличия на верхней поверхности крыла
    mark = spec.get("mark")
    if mark:
        mr = spec.get("mark_r", 2.4)
        mu = spec.get("mark_u", 0.62)
        le, ch = P._surface_shape(wing, mu)
        myy = le + ch * 0.45
        for sgn in (-1, 1):
            if mark == "usaf" and sgn == 1 and not spec.get("mark_both"):
                continue
            mxx = sgn * mu * half
            for (i, j, k) in zip(*np.nonzero((mat == P.M_WING) & above_empty)):
                mc = P._mark_color(mark, Xs[i] - mxx, PYs[j] - myy, mr)
                if mc:
                    g.v[i, j, k] = g.pal.get(mc)
        fy = spec.get("fuse_mark")
        if fy:
            for (i, j, k) in zip(*np.nonzero((mat == P.M_FUSE) & above_empty)):
                mc = P._mark_color(mark, Xs[i], PYs[j] - fy, 1.9)
                if mc:
                    g.v[i, j, k] = g.pal.get(mc)

    # кок винта
    props = []
    if not spec.get("jet"):
        hubs = []
        if spec.get("nose_prop", True):
            hw, rz, zc = fuse_at(0.0)
            hubs.append(("Prop", 0.0, zc))
        if spec.get("engine_props", True):
            for e in engines:
                if e.get("prop", True):
                    z0 = wing_z(e["x"] / half)
                    hubs.append(("Prop_R", e["x"], z0, e["y"]))
                    hubs.append(("Prop_L", -e["x"], z0, e["y"]))
        spin = spec.get("spinner", (40, 40, 40))
        for h in hubs:
            name, hx, hz = h[0], h[1], h[2]
            hy = h[3] if len(h) > 3 else 0.0
            for j in range(ny):
                q = PYs[j] - hy
                if not (-1.8 <= q <= 0.3):
                    continue
                r = 0.25 + 0.9 * (q + 1.8) / 2.1
                for i in range(nx):
                    for k in range(nz):
                        if (Xs[i] - hx) ** 2 + (Zs[k] - hz) ** 2 <= r * r:
                            g.v[i, j, k] = g.pal.get(spin)
            props.append((name, _prop_grid(prop), (hx, L / 2 - hy + 1.0, hz - zb)))
    g.parts_info = dict(mat=mat, Xs=Xs, PYs=PYs, L=L, maxR=maxR)
    return g, props


def split_parts(g):
    """Части для разваливания при гибели: фюзеляж, левое и правое крыло, хвост.

    Возвращает [(имя, сетка, центр части в координатах модели)]; сетка смещена так,
    что пивот части — её центр масс (части кувыркаются вокруг себя)."""
    info = g.parts_info
    mat, Xs, PYs, L, maxR = info["mat"], info["Xs"], info["PYs"], info["L"], info["maxR"]
    occ = g.v > 0
    X = Xs[:, None, None]
    PY = PYs[None, :, None]
    tail = occ & (PY > L * 0.66)
    side = occ & ~tail & (np.abs(X) > maxR + 0.8) & (mat != P.M_FUSE) & (mat != P.M_GLASS)
    groups = [("Part_tail", tail), ("Part_wing_l", side & (X < 0)), ("Part_wing_r", side & (X > 0))]
    body = occ & ~tail & ~side
    groups.insert(0, ("Part_body", body))
    out = []
    ox, oy, oz = g.origin
    for name, m in groups:
        idx = np.argwhere(m)
        if len(idx) == 0:
            continue
        c = (idx.mean(0) + 0.5) * g.size + np.array([ox, oy, oz])
        pg = Grid(1, 1, 1, g.size, (ox - c[0], oy - c[1], oz - c[2]), g.pal)
        pg.v = np.where(m, g.v, 0).astype(np.int32)
        out.append((name, pg, (float(c[0]), float(c[1]), float(c[2]))))
    return out


def _prop_grid(prop):
    """Лопасти винта в плоскости X–Z, пивот — втулка."""
    r = prop.get("r", 5)
    blades = prop.get("blades", 3)
    n = int(math.ceil(2 * (r + 0.5) * K)) + 1
    g = Grid(n, 1, n, VS, (-(n * VS) / 2, -VS / 2, -(n * VS) / 2), Palette())
    for i in range(n):
        for k in range(n):
            x = (i + 0.5) * VS - n * VS / 2
            z = (k + 0.5) * VS - n * VS / 2
            d = math.hypot(x, z)
            if d > r or d < 0.4:
                continue
            ang = math.atan2(z, x)
            for bi in range(blades):
                a0 = bi * 2 * math.pi / blades + 0.3
                da = (ang - a0 + math.pi) % (2 * math.pi) - math.pi
                width = 0.55 * (1.15 - 0.4 * d / r)
                if abs(da) * d <= width:
                    g.v[i, 0, k] = g.pal.get(TIP_COL if d > r * 0.82 else PROP_COL)
    return g
