"""Жадная сборка меша из вокселей с затенением в углах (AO в цветах вершин).

Грани одного цвета и одинакового AO в одном слое сливаются в прямоугольники,
поэтому полигонов в разы меньше, чем у «кубик = 12 треугольников».
Координаты на выходе — glTF: X вправо, Y вверх, −Z вперёд.
"""
import numpy as np

from .vox import SOLID, GLASS, EMISSIVE, WATER, srgb_to_linear

AO_LEVELS = np.array([0.52, 0.70, 0.85, 1.0])
OPAQUE = (SOLID, EMISSIVE)


def _shift(P, off, shape):
    """Срез дополненного на 1 массива P со смещением off → массив формы shape."""
    sl = tuple(slice(1 + o, 1 + o + n) for o, n in zip(off, shape))
    return P[sl]


def _greedy(keys):
    """keys — 2D int (−1 = нет грани). Возвращает [(u, v, du, dv, key)]."""
    nu, nv = keys.shape
    done = np.zeros_like(keys, dtype=bool)
    out = []
    k = keys.tolist()
    for u in range(nu):
        row = k[u]
        for v in range(nv):
            key = row[v]
            if key < 0 or done[u, v]:
                continue
            dv = 1
            while v + dv < nv and k[u][v + dv] == key and not done[u, v + dv]:
                dv += 1
            du = 1
            while u + du < nu:
                r = k[u + du]
                ok = True
                for t in range(v, v + dv):
                    if r[t] != key or done[u + du, t]:
                        ok = False
                        break
                if not ok:
                    break
                du += 1
            done[u:u + du, v:v + dv] = True
            out.append((u, v, du, dv, key))
    return out


def build(grid, kinds=OPAQUE, hide_by=OPAQUE, ao=True, core=None):
    """Меш из вокселей с материалами kinds. Грань скрыта, если сосед из hide_by.

    core — срез (tuple of slice) «своей» части сетки: остальное (каёмка из соседних
    чанков) только закрывает грани и участвует в AO, но граней не порождает.
    Возвращает (positions, normals, colors, indices) или None, если граней нет."""
    v = grid.v
    shape = v.shape
    mine = grid.kind_mask(kinds)
    if core is not None:
        keep = np.zeros(shape, dtype=bool)
        keep[core] = True
        mine &= keep
    if not mine.any():
        return None
    hide = np.pad(grid.kind_mask(hide_by), 1)
    occ = np.pad(grid.kind_mask(OPAQUE), 1)
    lin = srgb_to_linear(np.array(grid.pal.colors, dtype=np.float64))
    pos, nor, col, idx = [], [], [], []
    s = grid.size
    ox, oy, oz = grid.origin

    for a in range(3):
        ua, va = [x for x in range(3) if x != a]
        for sgn in (1, -1):
            n = [0, 0, 0]
            n[a] = sgn
            face = mine & ~_shift(hide, n, shape)
            if not face.any():
                continue
            if ao:
                codes = []
                for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    o_u = list(n)
                    o_u[ua] += du
                    o_v = list(n)
                    o_v[va] += dv
                    o_c = list(n)
                    o_c[ua] += du
                    o_c[va] += dv
                    s1 = _shift(occ, o_u, shape).astype(np.int32)
                    s2 = _shift(occ, o_v, shape).astype(np.int32)
                    c = _shift(occ, o_c, shape).astype(np.int32)
                    lvl = np.where((s1 + s2) == 2, 0, 3 - (s1 + s2 + c))
                    codes.append(lvl)
                aocode = codes[0] * 64 + codes[1] * 16 + codes[2] * 4 + codes[3]
            else:
                aocode = np.full(shape, 255, dtype=np.int64)
            key_all = np.where(face, v.astype(np.int64) * 256 + aocode, -1)
            for layer in range(shape[a]):
                sl = [slice(None)] * 3
                sl[a] = layer
                keys = key_all[tuple(sl)]
                if (keys < 0).all():
                    continue
                # keys индексируется (ua, va) в порядке возрастания осей
                for u0, v0, du, dv, key in _greedy(keys):
                    ci = key // 256
                    aq = key % 256
                    aos = [(aq >> 6) & 3, (aq >> 4) & 3, (aq >> 2) & 3, aq & 3]
                    plane = layer + (1 if sgn > 0 else 0)
                    corners = []
                    for cu, cv in ((u0, v0), (u0 + du, v0), (u0 + du, v0 + dv), (u0, v0 + dv)):
                        p = [0.0, 0.0, 0.0]
                        p[a] = plane
                        p[ua] = cu
                        p[va] = cv
                        wx, wy, wz = ox + p[0] * s, oy + p[1] * s, oz + p[2] * s
                        corners.append((wx, wz, -wy))
                    c0, c1, c3 = (np.array(corners[i]) for i in (0, 1, 3))
                    nrm = (float(n[0]), float(n[2]), float(-n[1]))
                    cr = np.cross(c1 - c0, c3 - c0)
                    order = [0, 1, 2, 3]
                    if np.dot(cr, nrm) < 0:
                        order = [0, 3, 2, 1]
                        aos = [aos[i] for i in order]
                        corners = [corners[i] for i in order]
                    base = len(pos)
                    rgb = lin[ci]
                    for k in range(4):
                        pos.append(corners[k])
                        nor.append(nrm)
                        f = AO_LEVELS[aos[k]] if ao else 1.0
                        col.append(rgb * f)
                    if aos[0] + aos[2] > aos[1] + aos[3]:
                        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
                    else:
                        idx += [base + 1, base + 2, base + 3, base + 1, base + 3, base]
    if not idx:
        return None
    return (np.array(pos, dtype=np.float32), np.array(nor, dtype=np.float32),
            np.array(col, dtype=np.float32), np.array(idx, dtype=np.uint32))


def build_all(grid, core=None):
    """Примитивы по материалам: {kind: (pos, nor, col, idx)}."""
    out = {}
    m = build(grid, (SOLID,), OPAQUE, core=core)
    if m:
        out[SOLID] = m
    m = build(grid, (EMISSIVE,), OPAQUE, ao=False, core=core)
    if m:
        out[EMISSIVE] = m
    m = build(grid, (GLASS,), (SOLID, EMISSIVE, GLASS), ao=False, core=core)
    if m:
        out[GLASS] = m
    m = build(grid, (WATER,), (SOLID, EMISSIVE, GLASS, WATER), ao=False, core=core)
    if m:
        out[WATER] = m
    return out
