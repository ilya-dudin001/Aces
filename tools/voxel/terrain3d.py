"""Воксельная местность миссии из генератора уровней игры (aces/gfx/terrain.py).

Карта строится тем же генератором и с тем же сидом, что в игре, но с полями
по бокам (pad): центральные 288 px совпадают с картой игры байт в байт,
а края нужны наклонной камере. Одна колонна вокселей — 2×2 px.

Мировые координаты (как в бою, 1 ед. = 1 px): x — от центра поля (−144…144
— игровое поле), y — вперёд по полёту (wy игры), z — вверх. В glTF/Godot:
(x, z, −y).

Миссия режется на полосы-чанки по CHUNK_PX вдоль полёта; к каждой — список
объектов. Всё описывается в level.json (см. bake_mission).
"""
import json
import math
import os
import zlib

import numpy as np

from aces import campaign_data as C
from aces.config import H, FIELD_W
from aces.game import levelgen
from aces.gfx import terrain as TR

from . import gltf, mesher
from .vox import Grid, Palette, WATER

TV = 2.0             # размер вокселя местности
PAD = 64             # поля по бокам, px (кратно 4 — дизеринг совпадает с игрой)
CHUNK_PX = 128       # длина чанка вдоль полёта, px
GROUND = 3           # высота земли в вокселях
DIRT = [(118, 90, 60), (104, 80, 54)]
WATER_COLS = [(46, 98, 150), (70, 134, 182), (120, 170, 200)]
BED_COL = (76, 92, 74)
BANK_COL = (150, 136, 96)
CRATER_IN, CRATER_RIM = (66, 54, 42), (124, 100, 70)
FOREST_TINT = np.array((46, 70, 34), np.float32)
PALETTE_SIZE = 28
FIELD_THEMES = ("normandy", "steppe", "channel")

# модели для наземных целей игры (World.gspawns): вид → (модель, масштаб, доп. модель)
GROUND_MODELS = {
    "tank": ("panzer4", 1.0, None), "tiger": ("panzer4", 1.25, None),
    "truck": ("truck", 1.0, None), "halftrack": ("halftrack", 1.0, None),
    "flak": ("flak38", 1.0, "sandbags"), "radar": ("radar", 1.0, None),
    "bunker": ("bunker", 1.0, None),
}


# ------------------------------------------------------------------
# ДАННЫЕ ИГРЫ
# ------------------------------------------------------------------
def mission_seed(m):
    return (zlib.crc32(m["id"].encode()) & 0xFFFF) * 7919 + 13


def mission_length(m):
    return int(m["duration"] * levelgen.SCROLL) + H + 2600


def game_world(m):
    """Настоящий World игры (без окна): расстановка наземных целей и волны — как в бою."""
    import pygame
    from aces import assets, font
    from aces.game.loadout import Loadout
    from aces.game.world import World
    from aces.save import Save
    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((8, 8))
    if not assets.player:
        font.init()
        assets.load()
    import tempfile
    sv = Save(os.path.join(tempfile.mkdtemp(), "s.json"))
    return World(m, Loadout(sv, "spitfire"), 1)


def _kmeans(samples, k, iters=12, seed=1):
    rng = np.random.default_rng(seed)
    cent = samples[rng.choice(len(samples), k, replace=False)].astype(np.float32)
    for _ in range(iters):
        d = ((samples[:, None, :] - cent[None, :, :]) ** 2).sum(-1)
        lab = d.argmin(1)
        for c in range(k):
            sel = samples[lab == c]
            if len(sel):
                cent[c] = sel.mean(0)
    return cent


def _nearest(cols, pal):
    """Индекс ближайшего цвета палитры для массива (..., 3), по кускам."""
    flat = cols.reshape(-1, 3)
    out = np.empty(len(flat), np.int32)
    for a in range(0, len(flat), 65536):
        d = ((flat[a:a + 65536, None, :] - pal[None, :, :]) ** 2).sum(-1)
        out[a:a + 65536] = d.argmin(1)
    return out.reshape(cols.shape[:-1])


# ------------------------------------------------------------------
# КАРТА МИССИИ
# ------------------------------------------------------------------
class MissionMap:
    def __init__(self, mid, world=None):
        self.m = m = C.MISSION_BY_ID[mid]
        self.seed = seed = mission_seed(m)
        self.length = mission_length(m)
        self.T = T = TR.generate(m["theme"], self.length, FIELD_W, seed=seed, pad=PAD)
        self.world = world
        nrows = self.length // 2
        self.ncols = ncols = (FIELD_W + 2 * PAD) // 2
        self.nrows = nrows
        img = T.raw_img[:nrows * 2].astype(np.float32)
        mat = T.raw_mat[:nrows * 2]
        # [i = колонка, j = ряд]
        col = img.reshape(nrows, 2, ncols, 2, 3).mean((1, 3)).transpose(1, 0, 2)
        m4 = mat.reshape(nrows, 2, ncols, 2)
        cnt = lambda k: (m4 == k).sum((1, 3)).T  # noqa: E731
        water = cnt(TR.MAT_WATER) >= 2
        forest = cnt(TR.MAT_FOREST) >= 2
        road = cnt(TR.MAT_ROAD) >= 2
        wp = np.pad(water, 1)
        near_w = np.zeros_like(water)
        for di in (0, 1, 2):
            for dj in (0, 1, 2):
                near_w |= wp[di:di + ncols, dj:dj + nrows]
        bank = near_w & ~water
        r, g, b = col[..., 0], col[..., 1], col[..., 2]
        wheat = (r > 140) & (g > 125) & (b < 112) & (r > g) & ~forest & ~road & ~water & ~bank
        if m["theme"] not in FIELD_THEMES:
            wheat[:] = False          # ряды посевов — только там, где генератор рисует поля
        I, J = np.mgrid[0:ncols, 0:nrows].astype(np.float32)
        PX, WY = I * 2 + 1 - PAD, J * 2 + 1       # центр колонны в координатах игры
        fpx = (PX + 10 * np.sin(WY / 90 + seed)) / 52.0
        fpy = WY / 38.0 + 0.3 * np.sin(PX / 70)
        pid = TR._hash(np.floor(fpx).astype(np.int64), np.floor(fpy).astype(np.int64), seed + 7)
        rows = (np.where(pid > 0.5, J, I).astype(np.int32) % 2) == 0
        field = ~forest & ~road & ~water & ~bank
        if m["theme"] not in FIELD_THEMES:
            field[:] = False
        hill = (TR.vnoise(I / 22.0, J / 22.0, seed + 77) > 0.7).astype(np.int32)
        top = np.full((ncols, nrows), GROUND, np.int32) + hill
        top[bank] = GROUND - 1
        top[water] = 1
        top[wheat & rows] += 1
        col[field & ~wheat & rows] *= 0.9
        col[wheat & ~rows] *= 0.86
        col[forest] = col[forest] * 0.6 + FOREST_TINT * 0.4
        # дизеринг 2D-карты даёт шахматку цветов — сглаживаем 3×3, иначе грани не сливаются
        cp = np.pad(col, ((1, 1), (1, 1), (0, 0)), mode="edge")
        blur = sum(cp[di:di + ncols, dj:dj + nrows] for di in range(3) for dj in range(3)) / 9.0
        keep_sharp = road | water | bank
        col = np.where(keep_sharp[..., None], col, blur)
        # палитра темы: k-means по цветам суши
        land = ~water & ~bank
        smp = col[land]
        rng = np.random.default_rng(seed)
        smp = smp[rng.choice(len(smp), min(30000, len(smp)), replace=False)]
        self.pal_rgb = _kmeans(smp, PALETTE_SIZE, seed=seed)
        cidx = _nearest(col, self.pal_rgb)
        # спеццвета идут после палитры
        n0 = PALETTE_SIZE
        self.special = {"bank": n0, "crater_in": n0 + 1, "crater_rim": n0 + 2}
        cidx[bank] = self.special["bank"]
        # воронки
        for kind, x, wy, size in T.places:
            if kind != "crater":
                continue
            ci, cj = (x + PAD) / 2, wy / 2
            rc = max(1.5, size / 4)
            i0, i1 = max(0, int(ci - rc - 1)), min(ncols, int(ci + rc + 2))
            j0, j1 = max(0, int(cj - rc - 1)), min(nrows, int(cj + rc + 2))
            for i in range(i0, i1):
                for j in range(j0, j1):
                    if water[i, j]:
                        continue
                    d = math.hypot(i + 0.5 - ci, j + 0.5 - cj) / rc
                    if d < 0.65:
                        top[i, j] = max(1, top[i, j] - 1)
                        cidx[i, j] = self.special["crater_in"]
                    elif d < 1.0:
                        cidx[i, j] = self.special["crater_rim"]
        self.top, self.cidx = top, cidx
        self.water, self.forest, self.road, self.bank, self.wheat, self.near_w = water, forest, road, bank, wheat, near_w
        ripple = TR.vnoise(I / 2.5, J / 1.2, seed + 5)
        self.ripple = np.where(ripple < 0.45, 0, np.where(ripple < 0.8, 1, 2))
        self._build_palette()

    def _build_palette(self):
        p = Palette()
        self.pidx = np.array([p.get(tuple(int(v) for v in c)) for c in self.pal_rgb]
                             + [p.get(BANK_COL), p.get(CRATER_IN), p.get(CRATER_RIM)], np.int32)
        self.dirt = [p.get(c) for c in DIRT]
        self.bed = p.get(BED_COL)
        self.wat = np.array([p.get(c, WATER) for c in WATER_COLS], np.int32)
        self.palette = p

    # --- геометрия чанка ---
    def chunk_grid(self, j0, j1):
        """Сетка рядов [j0, j1) с каёмкой по одному ряду с каждой стороны."""
        a, b = max(0, j0 - 1), min(self.nrows, j1 + 1)
        top = self.top[:, a:b]
        nz = int(top.max()) + 1
        z = np.arange(nz)[None, None, :]
        t = top[..., None]
        surf = self.pidx[self.cidx[:, a:b]][..., None]
        dirt = np.where(z < t - 2, self.dirt[1], self.dirt[0])
        v = np.where(z < t - 1, dirt, np.where(z == t - 1, surf, 0)).astype(np.int32)
        w = self.water[:, a:b]
        v[w, :] = 0
        v[w, 0] = self.bed
        v[..., 1][w] = self.wat[self.ripple[:, a:b][w]]
        g = Grid(1, 1, 1, TV, (-(FIELD_W / 2 + PAD), (a - j0) * TV, 0.0), self.palette)
        g.v = v
        core = (slice(None), slice(j0 - a, j0 - a + (j1 - j0)), slice(None))
        return g, core

    # --- расстановка ---
    def placements(self):
        """[(модель, x, y, z, yaw, масштаб)] в мировых координатах для всей миссии."""
        T = self.T
        out = []
        occ = self.water | self.road
        ncols, nrows = self.ncols, self.nrows

        def cell(px, wy):
            return int((px + PAD) // 2), int(wy // 2)

        def gz(px, wy):
            i, j = cell(px, wy)
            if 0 <= i < ncols and 0 <= j < nrows:
                return float(self.top[i, j] * TV)
            return GROUND * TV

        def mark(px, wy, rad):
            i, j = cell(px, wy)
            r = int(rad / 2) + 1
            occ[max(0, i - r):i + r + 1, max(0, j - r):j + r + 1] = True

        def free(px, wy, rad):
            i, j = cell(px, wy)
            r = int(rad / 2) + 1
            if not (r <= i < ncols - r and r <= j < nrows - r):
                return False
            return not occ[i - r:i + r + 1, j - r:j + r + 1].any()

        def curve_yaw(curve, wy):
            k = int(min(max(wy, 1), len(curve) - 2))
            return -math.degrees(math.atan2(curve[k + 1] - curve[k - 1], 2.0))

        def add(name, px, wy, z, yaw, s=1.0):
            out.append((name, px - FIELD_W / 2, float(wy), z, yaw, s))

        # мосты: дорога и железная дорога через реку
        if T.river_x is not None:
            for curve in (T.road_x, T.rail_x):
                if curve is None:
                    continue
                d = np.abs(curve - T.river_x)
                wy = 0
                while wy < len(d) - 10:
                    if d[wy] < 6:
                        seg = wy + int(np.argmin(d[wy:wy + 40]))
                        add("bridge", float(curve[seg]), seg, 0.0, curve_yaw(curve, seg))
                        mark(float(curve[seg]), seg, 14)
                        wy += 60
                    else:
                        wy += 1
        # наземные цели игры: в бою они двигаются и гибнут, поэтому не декорации чанка,
        # а отдельный список (self.ground_out) — место под ними только занимаем
        self.ground_out = []
        if self.world is not None:
            for wy, kind, p in self.world.gspawns:
                if "x" not in p:
                    continue
                px = float(p["x"])
                mdl = GROUND_MODELS.get(kind, (None, 1.0, None))
                self.ground_out.append(dict(
                    wy=float(wy), kind=kind, x=round(px - FIELD_W / 2, 2), z=gz(px, wy),
                    model=mdl[0], scale=mdl[1], extra=mdl[2], follow=p.get("follow"),
                    speed=float(p.get("speed", 0)), angle=float(p.get("angle", 0)), hunt=bool(p.get("hunt"))))
                if not p.get("speed"):
                    mark(px, wy, 16 if kind in ("flak", "radar", "bunker") else 8)
        # дома; в центре каждой крупной деревни — церковь
        houses = [(x, wy, s) for kind, x, wy, s in T.places if kind == "house"]
        villages = []
        for h in sorted(houses, key=lambda h: h[1]):
            if villages and h[1] - villages[-1][-1][1] < 120:
                villages[-1].append(h)
            else:
                villages.append([h])
        for vil in villages:
            cx = sum(h[0] for h in vil) / len(vil)
            cy = sum(h[1] for h in vil) / len(vil)
            centre = min(vil, key=lambda h: (h[0] - cx) ** 2 + (h[1] - cy) ** 2)
            for x, wy, s in vil:
                church = len(vil) >= 4 and (x, wy, s) == centre
                rad = 22 if church else 14
                i, j = cell(x, wy)
                if not (4 <= i < ncols - 4 and 4 <= j < nrows - 4) or self.near_w[i - 4:i + 5, j - 4:j + 5].any() \
                        or self.road[i - 2:i + 3, j - 2:j + 3].any() or not free(x, wy, rad - 6):
                    continue
                name = "church" if church else ("barn" if s % 7 == 0 else f"house_{s % 6}")
                yaw = curve_yaw(T.road_x, wy) + (90 if s % 3 == 0 else 0) if T.road_x is not None else 0.0
                add(name, x, wy, gz(x, wy), yaw)
                mark(x, wy, rad)
        # деревья: лес и живые изгороди — дрожащая сетка с шагом 5 px
        hedge_px = self._hedges()
        nrng = np.random.default_rng(self.seed + 3)
        ys, xs = np.mgrid[2:self.length - 2:5, -PAD + 2:FIELD_W + PAD - 2:5].astype(np.float32)
        xs += nrng.uniform(-2.0, 2.0, xs.shape)
        ys += nrng.uniform(-2.0, 2.0, ys.shape)
        roll = nrng.random(xs.shape)
        pick = nrng.integers(0, 1 << 30, xs.shape)
        for k in np.ndindex(xs.shape):
            px, wy = float(xs[k]), float(ys[k])
            i, j = cell(px, wy)
            if not (0 <= i < ncols and 0 <= j < nrows) or occ[i, j]:
                continue
            rr, pk = roll[k], int(pick[k])
            if self.forest[i, j]:
                if rr < 0.42:
                    name = f"tree_dark_{pk % 4}" if pk % 5 < 3 else f"tree_{pk % 6}"
                    add(name, px, wy, gz(px, wy), (pk % 360) * 1.0, 0.9 + (pk % 21) / 100)
            elif hedge_px[min(int(wy), self.length - 1), min(int(px) + PAD, FIELD_W + 2 * PAD - 1)] \
                    and not self.wheat[i, j] and rr < 0.5:
                name = f"tree_{pk % 6}" if pk % 5 < 3 else f"bush_{pk % 3}"
                add(name, px, wy, gz(px, wy), (pk % 360) * 1.0, 0.75 + (pk % 21) / 100)
        return out

    def _hedges(self):
        seed = self.seed
        Y, X = np.mgrid[0:self.length, 0:FIELD_W + 2 * PAD].astype(np.float32)
        X -= PAD
        wx = X + 10 * np.sin(Y / 90 + seed)
        px = wx / 52.0
        py = Y / 38.0 + 0.3 * np.sin(X / 70)
        fx, fy = px - np.floor(px), py - np.floor(py)
        return (fx < 0.05) | (fy < 0.06)


# ------------------------------------------------------------------
# ЭКСПОРТ
# ------------------------------------------------------------------
def _prop_meshes(sc, names):
    from .bake import PROP_MODELS
    ids = {}
    for name in names:
        ids[name] = sc.add_mesh(name, mesher.build_all(PROP_MODELS[name]()))
    return ids


def height_map(mm, cell=8):
    """Грубая карта для эффектов (куда падают обломки): ячейка cell px.

    rows[j][i] — цифра высоты земли в вокселях (×TV ед.) или «w» — вода.
    i — от левого края карты с полями (x = x0 + i·cell), j — по wy (wy = j·cell)."""
    k = cell // 2
    nc, nr = mm.ncols // k, mm.nrows // k
    top = mm.top[:nc * k, :nr * k].reshape(nc, k, nr, k).max((1, 3))
    wat = mm.water[:nc * k, :nr * k].reshape(nc, k, nr, k).mean((1, 3)) > 0.5
    rows = []
    for j in range(nr):
        rows.append("".join("w" if wat[i, j] else str(min(9, int(top[i, j]))) for i in range(nc)))
    return dict(cell=cell, x0=-(FIELD_W / 2 + PAD), voxel=TV, rows=rows)


def ground_yaw(g, mm):
    """Курс наземной цели в градусах (как yaw объектов): вдоль дороги/рельсов или по angle игры."""
    T = mm.T
    curve = T.road_x if g["follow"] == "road" else (T.rail_x if g["follow"] == "rail" else None)
    if curve is not None:
        k = int(min(max(g["wy"], 1), len(curve) - 2))
        yaw = -math.degrees(math.atan2(curve[k + 1] - curve[k - 1], 2.0))
        return yaw + (180 if g["speed"] < 0 else 0)
    return g["angle"]


def ground_places(mm):
    """Наземные цели как неподвижные объекты (для сцен без боя)."""
    out = []
    for g in mm.ground_out:
        if not g["model"]:
            continue
        if g["extra"]:
            out.append((g["extra"], g["x"], g["wy"], g["z"], 0.0, 1.0))
        out.append((g["model"], g["x"], g["wy"], g["z"] + (0.5 if g["extra"] else 0.0), ground_yaw(g, mm), g["scale"]))
    return out


def battle_data(world, mm):
    """Всё, что нужно бою в Godot, посчитанное настоящим кодом игры (aces/game).

    air_spawns — самолёты каждой волны в начальном состоянии: levelgen.spawn_formation
    выполняется здесь, на настоящем World, поэтому формации совпадают с игрой без
    повторения генератора случайных чисел Python в GDScript."""
    from aces import data
    from aces.game import levelgen as LG
    T = mm.T
    lo = world.lo
    loadout = {k: v for k, v in vars(lo).items()
               if isinstance(v, (int, float, bool, str)) and not k.startswith("_")}
    loadout["lv"] = dict(lo.lv)
    spawns, groups = [], {}
    world.enemies.clear()
    for t, eid, form, p in world.waves:
        lst = LG.spawn_formation(world, eid, form, p)
        groups[p["group"]] = len(lst)
        for e in lst:
            spawns.append(dict(t=round(t, 3), eid=eid, x=round(e.x, 2), y=round(e.y, 2), move=e.move,
                               dir=e.dir, stop_y=round(e.stop_y, 2), phase=round(float(e.phase), 3),
                               amp=float(e.kw.get("amp", 12 if e.move == "dive" else 60)),
                               hold=float(e.kw.get("hold", 3.5)), spd=float(e.kw.get("spd", 1.0)),
                               vx0=round(float(getattr(e, "vx0", 0.0)), 3), group=p["group"],
                               hp=round(e.max_hp, 2), cd=round(e.cd, 3)))
        world.enemies.clear()
    world.groups.clear()
    kinds_air = sorted({s["eid"] for s in spawns})
    kinds_ground = sorted({g["kind"] for g in mm.ground_out})

    def curve(c):
        return None if c is None else [round(float(v) - FIELD_W / 2, 1) for v in c[:mm.length:2]]
    m = world.m
    return dict(
        type=m["type"], goal=m.get("goal") or {}, duration=m["duration"], level=world.level, reward=m["reward"],
        diff=world.diff, hp_scale=world.hp_scale, coin_scale=world.coin_scale,
        bullet_speed=world.bullet_speed, fire_mult=world.fire_mult(),
        loadout=loadout, plane=lo.id,
        air=[dict(data.AIR[k], id=k) for k in kinds_air],
        ground=[dict(data.GROUND[k], id=k) for k in kinds_ground],
        air_spawns=spawns, groups={str(k): v for k, v in groups.items()},
        road_x=curve(T.road_x), rail_x=curve(T.rail_x), curve_step=2,
    )


def bake_mission(mid, out_dir, log=print):
    """Миссия целиком: чанки местности + level.json.

    level.json:
      mission, theme, time, weather, length (px), field_w, pad, voxel, scroll (px/с), chunk_px,
      chunks: [{file, y0, y1, props: [[модель, x, y, z, yaw, масштаб], ...]}],
      ground: [{wy, kind, x, z, model, scale, extra, follow, speed, angle, hunt}] — наземные цели
              игры (World.gspawns); модели не входят в чанки, бой создаёт их сам,
      air: [[время, вид, формация]] — волны (World.waves),
      battle: данные боя — см. battle_data.
    Модели объектов — props/<модель>.glb (общие для всех миссий).
    """
    import time
    t0 = time.time()
    m = C.MISSION_BY_ID[mid]
    world = game_world(m)
    mm = MissionMap(mid, world)
    t1 = time.time()
    places = mm.placements()
    t2 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    rows = CHUNK_PX // 2
    chunks = []
    total = 0
    for n, j0 in enumerate(range(0, mm.nrows, rows)):
        j1 = min(mm.nrows, j0 + rows)
        g, core = mm.chunk_grid(j0, j1)
        sc = gltf.Scene()
        y0 = j0 * TV
        sc.add_node(f"Chunk_{n:03d}", sc.add_mesh("Terrain", mesher.build_all(g, core)),
                    translation=(0.0, 0.0, -y0))
        fn = f"chunk_{n:03d}.glb"
        total += sc.write(os.path.join(out_dir, fn))
        y1 = j1 * TV
        own = [[p[0], round(p[1], 2), round(p[2], 2), round(p[3], 2), round(p[4], 1), round(p[5], 2)]
               for p in places if y0 <= p[2] < y1]
        chunks.append(dict(file=fn, y0=y0, y1=y1, props=own))
    t3 = time.time()
    ground = [dict(g, yaw=round(ground_yaw(g, mm), 1)) for g in mm.ground_out]
    air = [[round(t, 2), eid, form] for t, eid, form, _ in world.waves]
    level = dict(mission=mid, name=m["name"], theme=m["theme"], time=m.get("time", "day"),
                 weather=m.get("weather", "clear"), length=mm.length, field_w=FIELD_W, pad=PAD, voxel=TV,
                 scroll=levelgen.SCROLL, chunk_px=CHUNK_PX, duration=m["duration"],
                 chunks=chunks, ground=ground, air=air,
                 models=sorted({p[0] for p in places} | {g[k] for g in ground for k in ("model", "extra") if g[k]}),
                 battle=battle_data(world, mm), hmap=height_map(mm))
    with open(os.path.join(out_dir, "level.json"), "w", encoding="utf-8") as f:
        json.dump(level, f, ensure_ascii=False, separators=(",", ":"))
    log(f"миссия {mid}: {len(chunks)} чанков, {total / 1e6:.1f} МБ, объектов {len(places)}, "
        f"целей {len(ground)}; карта {t1 - t0:.1f} с, расстановка {t2 - t1:.1f} с, меши {t3 - t2:.1f} с")
    return level


def bake_normandy_test(path, mid="1-3", y_center=None):
    """Один кусок миссии одним .glb (для сцены style_test): ряды вокруг y_center + объекты."""
    m = C.MISSION_BY_ID[mid]
    world = game_world(m)
    mm = MissionMap(mid, world)
    places = mm.placements()
    if y_center is None:
        y_center = 2912.0
    j0 = int((y_center - 256) // 2)
    j1 = j0 + 256
    g, core = mm.chunk_grid(j0, j1)
    sc = gltf.Scene()
    root = sc.add_node("NormandyTest")
    sc.add_node("Terrain", sc.add_mesh("Terrain", mesher.build_all(g, core)), parent=root,
                translation=(0.0, 0.0, -(j0 * TV - y_center)))
    own = [p for p in places + ground_places(mm) if j0 * TV <= p[2] < j1 * TV]
    ids = _prop_meshes(sc, sorted({p[0] for p in own}))
    for name, x, y, z, yaw, s in own:
        sc.add_node(name, ids[name], translation=(x, z, -(y - y_center)), rotation=gltf.yaw_quat(yaw),
                    scale=(s, s, s) if s != 1.0 else None, parent=root)
    size = sc.write(path)
    print(f"кусок {mid} вокруг y={y_center}: объектов {len(own)}, {size // 1024} КБ")
    return own
