"""Воксельная местность из генератора уровней игры (aces/gfx/terrain.py).

Берём те же карты, что у 2D-версии: цвет и материалы в полном разрешении,
русла, дороги, места домов и воронок. Одна колонна вокселей = 2×2 px
(воксель местности — 2 мировые единицы). Сверху колонны — цвет поверхности,
ниже — грунт, поэтому уступы рельефа показывают землю, как на референсе.
"""
import math
import random
import zlib

import numpy as np

from aces import campaign_data as C
from aces.game import levelgen
from aces.gfx import terrain as TR
from aces.config import H, FIELD_W

from . import gltf, mesher, props
from .vox import Grid, Palette, SOLID, WATER

TV = 2.0                 # размер вокселя местности
WIN_W, WIN_L = 416, 512  # окно в пикселях карты: поле 288 px + поля по бокам под перспективу
GROUND = 3               # высота земли в вокселях
DIRT = [(118, 90, 60), (104, 80, 54)]
WATER_COL = (46, 98, 150)
BED_COL = (76, 92, 74)


def mission_terrain(mid, width=WIN_W):
    """Местность миссии с тем же сидом, что в игре. Ширина больше игрового поля (FIELD_W):
    наклонной камере нужны поля по бокам."""
    m = C.MISSION_BY_ID[mid]
    seed = (zlib.crc32(m["id"].encode()) & 0xFFFF) * 7919 + 13
    length = int(m["duration"] * levelgen.SCROLL) + H + 2600
    return TR.generate(m["theme"], length, max(width, FIELD_W), seed=seed), seed


def pick_window(T):
    """Кусок длиной WIN_L с деревней, рекой, лесом и мостом — как на референсе."""
    best, best_wy = -1e9, 0
    houses = [p for p in T.places if p[0] == "house"]
    for wy0 in range(200, T.raw_mat.shape[0] - WIN_L - 200, 16):
        win = T.raw_mat[wy0:wy0 + WIN_L]
        water = (win == TR.MAT_WATER).mean()
        forest = (win == TR.MAT_FOREST).mean()
        # в кадре — средняя часть куска (0.3…0.72 длины): деревня и мост должны попасть туда
        a, b = wy0 + int(WIN_L * 0.3), wy0 + int(WIN_L * 0.72)
        nh = sum(1 for p in houses if a < p[2] < b and 60 < p[1] < WIN_W - 60)
        cross = 0
        if T.river_x is not None and T.road_x is not None:
            d = np.abs(T.road_x[a:b] - T.river_x[a:b])
            cross = 1 if (d < 5).any() else 0
        score = min(nh, 6) * 2 + cross * 5 - abs(water - 0.1) * 30 - abs(forest - 0.25) * 12
        if score > best:
            best, best_wy = score, wy0
    return best_wy


def _hedges(seed, wy0):
    """Маска живых изгородей (та же формула, что в terrain._fields)."""
    Y, X = np.mgrid[wy0:wy0 + WIN_L, 0:WIN_W].astype(np.float32)
    wx = X + 10 * np.sin(Y / 90 + seed)
    px = wx / 52.0
    py = Y / 38.0 + 0.3 * np.sin(X / 70)
    fx, fy = px - np.floor(px), py - np.floor(py)
    return (fx < 0.05) | (fy < 0.06)


def _q(c, step=6):
    return tuple(int(round(v / step) * step) for v in c)


def build(T, seed, wy0):
    """Возвращает (grid местности, список размещений [(модель, x, y, z, yaw, scale)])."""
    rnd = random.Random(seed + wy0)
    img = T.raw_img[wy0:wy0 + WIN_L].astype(np.float32)
    mat = T.raw_mat[wy0:wy0 + WIN_L]
    nx, ny = WIN_W // 2, WIN_L // 2
    col = img.reshape(ny, 2, nx, 2, 3).mean((1, 3)).transpose(1, 0, 2)        # [i, j]
    m4 = mat.reshape(ny, 2, nx, 2)
    water = ((m4 == TR.MAT_WATER).sum((1, 3)) >= 2).T
    forest = ((m4 == TR.MAT_FOREST).sum((1, 3)) >= 2).T
    road = ((m4 == TR.MAT_ROAD).sum((1, 3)) >= 2).T
    near_w = np.zeros_like(water)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            near_w |= np.roll(np.roll(water, di, 0), dj, 1)
    bank = near_w & ~water
    r, g, b = col[..., 0], col[..., 1], col[..., 2]
    wheat = (r > 140) & (g > 125) & (b < 112) & (r > g) & ~forest & ~road & ~water & ~bank
    hill = np.zeros((nx, ny), dtype=np.int32)
    for i in range(nx):
        for j in range(ny):
            hill[i, j] = 1 if TR.vnoise(i / 22.0, (j + wy0 / 2) / 22.0, seed + 77) > 0.7 else 0
    # ряды посевов: направление — по номеру поля, как в terrain._fields
    I, J = np.mgrid[0:nx, 0:ny].astype(np.float32)
    PX, WY = I * 2 + 1, J * 2 + 1 + wy0
    fpx = (PX + 10 * np.sin(WY / 90 + seed)) / 52.0
    fpy = WY / 38.0 + 0.3 * np.sin(PX / 70)
    pid = TR._hash(np.floor(fpx).astype(np.int64), np.floor(fpy).astype(np.int64), seed + 7)
    rows = np.where(pid > 0.5, J, I).astype(np.int32) % 2 == 0
    field = ~forest & ~road & ~water & ~bank
    top = np.full((nx, ny), GROUND, dtype=np.int32) + hill
    top[bank] = GROUND - 1
    top[water] = 1
    top[wheat & rows] += 1
    col[field & ~wheat & rows] *= 0.9
    col[wheat & ~rows] *= 0.86

    # воронки
    craters = []
    for kind, x, wy, size in T.places:
        if kind != "crater" or not (wy0 + 8 < wy < wy0 + WIN_L - 8):
            continue
        ci, cj = x / 2, (wy - wy0) / 2
        rc = max(1.5, size / 4)
        craters.append((ci, cj, rc))
        for i in range(int(ci - rc - 1), int(ci + rc + 2)):
            for j in range(int(cj - rc - 1), int(cj + rc + 2)):
                if 0 <= i < nx and 0 <= j < ny and not water[i, j]:
                    d = math.hypot(i + 0.5 - ci, j + 0.5 - cj) / rc
                    if d < 0.65:
                        top[i, j] = max(1, top[i, j] - 1)
                        col[i, j] = (66, 54, 42)
                    elif d < 1.0:
                        col[i, j] = (124, 100, 70)

    nz = int(top.max()) + 1
    grid = Grid(nx, ny, nz, TV, (-WIN_W / 2, -WIN_L / 2, 0.0), Palette())
    pal = grid.pal
    dirt = [pal.get(c) for c in DIRT]
    bed = pal.get(BED_COL)
    wat = [pal.get(c, WATER) for c in (WATER_COL, (70, 134, 182), (120, 170, 200))]
    for i in range(nx):
        for j in range(ny):
            t = top[i, j]
            if water[i, j]:
                grid.v[i, j, 0] = bed
                ripple = TR.vnoise(i / 2.5, (j + wy0 / 2) / 1.2, seed + 5)
                grid.v[i, j, 1] = wat[0 if ripple < 0.45 else (1 if ripple < 0.8 else 2)]
                continue
            grid.v[i, j, :t - 1] = dirt[(i + j) % 2]
            c = col[i, j]
            if forest[i, j]:
                c = (c * 0.6 + np.array((46, 70, 34)) * 0.4)
            if bank[i, j]:
                c = (150, 136, 96)
            grid.v[i, j, t - 1] = pal.get(_q(c))

    # --- размещения ---
    places = []
    occupied = np.zeros((nx, ny), dtype=bool)
    occupied |= water | road

    def wpos(px, wy):
        return px - WIN_W / 2, wy - wy0 - WIN_L / 2

    def ground_z(px, wy):
        i, j = int(px // 2), int((wy - wy0) // 2)
        if 0 <= i < nx and 0 <= j < ny:
            return float(top[i, j] * TV)
        return GROUND * TV

    def road_yaw(wy):
        k = int(min(max(wy, 1), len(T.road_x) - 2))
        dx = T.road_x[k + 1] - T.road_x[k - 1]
        return -math.degrees(math.atan2(dx, 2.0))

    def mark(px, wy, rad):
        i, j = int(px // 2), int((wy - wy0) // 2)
        r2 = int(rad / 2) + 1
        occupied[max(0, i - r2):i + r2 + 1, max(0, j - r2):j + r2 + 1] = True

    # мост там, где дорога пересекает реку
    if T.river_x is not None:
        d = np.abs(T.road_x[wy0 + 30:wy0 + WIN_L - 30] - T.river_x[wy0 + 30:wy0 + WIN_L - 30])
        k = int(np.argmin(d))
        if d[k] < 6:
            wy = wy0 + 30 + k
            px = float(T.road_x[wy])
            places.append(("bridge", *wpos(px, wy), 0.0, road_yaw(wy), 1.0))
    # дома, церковь в центре самой крупной деревни
    houses = [(x, wy, s) for kind, x, wy, s in T.places if kind == "house" and wy0 + 10 < wy < wy0 + WIN_L - 10]
    if houses:
        cx = sum(h[0] for h in houses) / len(houses)
        cy = sum(h[1] for h in houses) / len(houses)
        ci = min(range(len(houses)), key=lambda n: (houses[n][0] - cx) ** 2 + (houses[n][1] - cy) ** 2)
    for n, (x, wy, s) in enumerate(houses):
        i, j = int(x // 2), int((wy - wy0) // 2)
        if not (4 <= i < nx - 4 and 4 <= j < ny - 4) or near_w[i - 4:i + 5, j - 4:j + 5].any() \
                or road[i - 2:i + 3, j - 2:j + 3].any():
            continue
        name = "church" if (n == ci and len(houses) >= 4) else ("barn" if s % 7 == 0 else f"house_{s % 6}")
        yaw = road_yaw(wy) + (90 if s % 3 == 0 else 0)
        places.append((name, *wpos(x, wy), ground_z(x, wy), yaw, 1.0))
        mark(x, wy, 14 if name != "church" else 22)
    # постановка как на референсе: колонна танков, две зенитки, радар
    for n, f in enumerate((0.44, 0.48, 0.52)):
        wy = int(wy0 + WIN_L * f)
        px = float(T.road_x[wy])
        places.append(("panzer4", *wpos(px, wy), ground_z(px, wy), road_yaw(wy) + 180, 1.0))
    for f, side in ((0.42, -1), (0.47, 1)):
        wy = int(wy0 + WIN_L * f)
        for off in range(30, 90, 4):
            px = float(T.road_x[wy]) + side * off
            i, j = int(px // 2), int((wy - wy0) // 2)
            if 6 <= i < nx - 6 and not occupied[max(0, i - 4):i + 5, max(0, j - 4):j + 5].any():
                places.append(("sandbags", *wpos(px, wy), ground_z(px, wy), 0.0, 1.0))
                places.append(("flak38", *wpos(px, wy), ground_z(px, wy) + 0.5, side * 30.0, 1.0))
                mark(px, wy, 16)
                break
    for f in (0.63, 0.6, 0.66, 0.57):
        wy = int(wy0 + WIN_L * f)
        done = False
        for px in range(int(WIN_W * 0.68), int(WIN_W * 0.3), -6):
            i, j = int(px // 2), int((wy - wy0) // 2)
            if not occupied[max(0, i - 7):i + 8, max(0, j - 7):j + 8].any():
                places.append(("radar", *wpos(px, wy), ground_z(px, wy), 200.0, 1.0))
                done = True
                break
        if done:
            break
    # деревья: лес и изгороди
    hedge = _hedges(seed, wy0)
    for wy in range(wy0 + 2, wy0 + WIN_L - 2, 4):
        for x in range(2, WIN_W - 2, 4):
            jx = x + rnd.uniform(-1.6, 1.6)
            jy = wy + rnd.uniform(-1.6, 1.6)
            i, j = int(jx // 2), int((jy - wy0) // 2)
            if not (0 <= i < nx and 0 <= j < ny) or occupied[i, j]:
                continue
            in_forest = forest[i, j]
            in_hedge = hedge[int(jy - wy0), int(jx)] and not wheat[i, j]
            if in_forest and rnd.random() < 0.34:
                places.append((f"tree_dark_{rnd.randrange(4)}" if rnd.random() < 0.6 else f"tree_{rnd.randrange(6)}",
                               *wpos(jx, jy), ground_z(jx, jy), rnd.uniform(0, 360), rnd.uniform(0.6, 0.85)))
                mark(jx, jy, 5)
            elif in_hedge and rnd.random() < 0.45:
                nm = f"tree_{rnd.randrange(6)}" if rnd.random() < 0.6 else f"bush_{rnd.randrange(3)}"
                places.append((nm, *wpos(jx, jy), ground_z(jx, jy), rnd.uniform(0, 360), rnd.uniform(0.5, 0.75)))
                mark(jx, jy, 4)
    return grid, places


def bake_normandy_test(path, mid="1-3"):
    T, seed = mission_terrain(mid)
    wy0 = pick_window(T)
    grid, places = build(T, seed, wy0)
    sc = gltf.Scene()
    root = sc.add_node("NormandyTest")
    sc.add_node("Terrain", sc.add_mesh("Terrain", mesher.build_all(grid)), parent=root)
    from .bake import PROP_MODELS
    mesh_ids = {}
    for name, x, y, z, yaw, s in places:
        if name not in mesh_ids:
            mesh_ids[name] = sc.add_mesh(name, mesher.build_all(PROP_MODELS[name]()))
        sc.add_node(name, mesh_ids[name], translation=(x, z, -y), rotation=gltf.yaw_quat(yaw),
                    scale=(s, s, s) if s != 1.0 else None, parent=root)
    size = sc.write(path)
    print(f"местность {mid}: окно wy={wy0}, объектов {len(places)}, {size // 1024} КБ")
    return places
