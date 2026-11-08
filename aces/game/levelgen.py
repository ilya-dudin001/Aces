"""Генератор сценария уровня: волны воздушных врагов и расстановка наземных целей."""
import math
import random

from ..config import FIELD_W, H
from ..gfx import terrain as TR

SCROLL = 26.0  # пикселей в секунду

FORMATIONS = {
    "bf109": ["v_dive", "swoop_line", "side_pair", "loop_pair"],
    "fw190": ["strafe_line", "swoop_line", "v_dive"],
    "bf110": ["strafe_pair", "side_pair"],
    "ju87": ["dive_column", "strafe_line"],
    "he111": ["bomber_pair", "bomber_single"],
    "ju88": ["bomber_single", "bomber_pair"],
    "me262": ["pass_single", "pass_pair"],
    "me163": ["climb"],
    "fw189": ["strafe_single"],
}


def _wchoice(rnd, items):
    tot = sum(w for _, w in items)
    r = rnd.uniform(0, tot)
    for it, w in items:
        r -= w
        if r <= 0:
            return it
    return items[-1][0]


def air_waves(mission, rnd, scale=1.0):
    """Список (время, тип, формация, параметры)."""
    dur = mission["duration"]
    dens = mission["density"] * scale
    out = []
    t = 3.0
    gid = 0
    while t < dur:
        prog = t / dur
        eid = _wchoice(rnd, mission["air"])
        form = rnd.choice(FORMATIONS[eid])
        gid += 1
        out.append((t, eid, form, dict(group=gid, seed=rnd.random(), prog=prog)))
        gap = (4.2 - 2.0 * prog) / dens
        if form.startswith("bomber"):
            gap += 1.5
        t += gap * rnd.uniform(0.8, 1.2)
    # «Звёздная» волна посередине уровня
    mid = dur * 0.55
    heavy = [e for e, _ in mission["air"] if e in ("he111", "ju88")] or ["bf110"]
    gid += 1
    out.append((mid, heavy[0], "bomber_pair", dict(group=gid, seed=0.5, prog=0.55)))
    out.append((mid + 0.5, mission["air"][0][0], "v_dive", dict(group=gid + 1, seed=0.2, prog=0.55)))
    out.sort(key=lambda e: e[0])
    return out


def ground_spawns(mission, terrain, rnd, scale=1.0):
    """Список (wy, тип, параметры) вдоль трассы."""
    dur = mission["duration"]
    end = int(dur * SCROLL) + H
    dens = mission["density"] * scale
    out = []
    mm = terrain.matmap
    wy = 420
    pool = mission["ground"]

    def mat(x, y):
        yi, xi = int(y) // 4, int(x) // 4
        if 0 <= yi < mm.shape[0] and 0 <= xi < mm.shape[1]:
            return mm[yi, xi]
        return 255

    while wy < end:
        kind = _wchoice(rnd, pool)
        if kind in ("truck", "tank", "tiger", "halftrack"):
            n = rnd.randint(2, 4) if kind != "tiger" else rnd.randint(1, 2)
            if terrain.road_x is not None and rnd.random() < 0.8:
                spd = rnd.choice((-12, 10, 14))
                for i in range(n):
                    y = wy + i * 28
                    if y < len(terrain.road_x):
                        k2 = kind if i else kind
                        if kind == "truck" and i == n - 1 and "halftrack" in dict(pool):
                            k2 = "halftrack"
                        out.append((y, k2, dict(x=float(terrain.road_x[y]), follow="road", speed=spd)))
            else:
                x0 = rnd.uniform(40, FIELD_W - 40)
                ang = rnd.choice((180, 160, 200, 90, 270))
                for i in range(n):
                    x = x0 + (i - n / 2) * 24
                    if mat(x, wy) in (TR.MAT_LAND, TR.MAT_ROAD, TR.MAT_FOREST, TR.MAT_CITY):
                        out.append((wy + rnd.randint(-8, 8), kind, dict(x=x, angle=ang, speed=rnd.choice((0, 8)))))
        elif kind in ("flak", "bunker", "factory", "hangar", "fuel", "radar"):
            for _ in range(8):
                x = rnd.uniform(24, FIELD_W - 24)
                if terrain.road_x is not None and kind in ("flak", "bunker") and rnd.random() < 0.6:
                    x = float(terrain.road_x[min(wy, len(terrain.road_x) - 1)]) + rnd.choice((-1, 1)) * rnd.uniform(22, 40)
                if mat(x, wy) != TR.MAT_WATER and 16 < x < FIELD_W - 16:
                    out.append((wy, kind, dict(x=x, angle=0)))
                    if kind == "flak" and rnd.random() < 0.5:
                        x2 = x + rnd.choice((-30, 30))
                        if 16 < x2 < FIELD_W - 16 and mat(x2, wy) != TR.MAT_WATER:
                            out.append((wy + 16, kind, dict(x=x2, angle=0)))
                    break
        elif kind in ("sboat", "destroyer", "cargo"):
            for _ in range(10):
                x = rnd.uniform(30, FIELD_W - 30)
                ok = all(mat(x + dx, wy + dy) == TR.MAT_WATER for dx in (-14, 0, 14) for dy in (-40, 0, 40))
                if ok:
                    if kind == "sboat":
                        for i in range(rnd.randint(2, 3)):
                            out.append((wy + i * 30, kind, dict(x=x + i * 14 - 14, angle=180, speed=22)))
                    else:
                        ang = rnd.choice((180, 170, 190))
                        out.append((wy, kind, dict(x=x, angle=ang, speed=6)))
                    break
        elif kind == "loco":
            out.extend(train(terrain, wy, rnd))
        wy += int(rnd.uniform(110, 190) / dens)
    out.sort(key=lambda e: e[0])
    return out


def train(terrain, wy, rnd, hunt=False):
    """Поезд вдоль железной дороги: паровоз + вагоны."""
    out = []
    if terrain.rail_x is None:
        return out
    spd = rnd.choice((-16, 14))
    cars = ["loco"] + [rnd.choice(("boxcar", "boxcar", "flakcar")) for _ in range(rnd.randint(3, 5))]
    for i, c in enumerate(cars):
        y = wy + (i * 30 if spd < 0 else -i * 30)
        if 0 < y < len(terrain.rail_x):
            p = dict(x=float(terrain.rail_x[y]), follow="rail", speed=spd)
            if hunt and c == "loco":
                p["hunt"] = True
            out.append((y, c, p))
    return out


def spawn_formation(world, eid, form, p):
    """Создаёт самолёты формации в мире."""
    from .entities import AirEnemy
    rnd = random.Random(p["seed"] * 1000)
    g = p["group"]
    W = FIELD_W
    lst = []
    px = world.player.x
    if form == "v_dive":
        n = rnd.choice((3, 5))
        cx = rnd.uniform(70, W - 70)
        for i in range(n):
            k = i - n // 2
            lst.append(AirEnemy(world, eid, cx + k * 22, -20 - abs(k) * 16, "dive", group=g, amp=8,
                                phase=rnd.random() * 6))
    elif form == "swoop_line":
        n = 4
        left = rnd.random() < 0.5
        x0 = 40 if left else W - 40
        for i in range(n):
            lst.append(AirEnemy(world, eid, x0, -20 - i * 26, "swoop", group=g, dir=1 if left else -1,
                                amp=rnd.uniform(80, 150)))
    elif form == "side_pair":
        left = rnd.random() < 0.5
        y0 = rnd.uniform(30, 120)
        for i in range(2):
            lst.append(AirEnemy(world, eid, (-20 - i * 30) if left else (W + 20 + i * 30), y0 + i * 16, "side",
                                group=g, dir=1 if left else -1, phase=i))
    elif form == "loop_pair":
        for i, d in enumerate((-1, 1)):
            lst.append(AirEnemy(world, eid, W / 2 + d * 50, -20, "loop", group=g, dir=d))
    elif form == "strafe_line":
        n = 3
        cx = rnd.uniform(60, W - 60)
        for i in range(n):
            k = i - 1
            lst.append(AirEnemy(world, eid, cx + k * 34, -20 - abs(k) * 10, "strafe", group=g,
                                stop_y=rnd.uniform(40, 110), hold=rnd.uniform(3, 5), phase=i))
    elif form == "strafe_pair":
        for i in range(2):
            lst.append(AirEnemy(world, eid, W / 2 + (i - 0.5) * 90 + rnd.uniform(-20, 20), -24, "strafe",
                                group=g, stop_y=rnd.uniform(50, 100), hold=4.5, phase=i))
    elif form == "strafe_single":
        lst.append(AirEnemy(world, eid, rnd.uniform(60, W - 60), -24, "strafe", group=g, stop_y=70, hold=6))
    elif form == "dive_column":
        x = rnd.uniform(40, W - 40)
        for i in range(3):
            lst.append(AirEnemy(world, eid, x, -20 - i * 34, "dive", group=g, amp=16, phase=i * 0.6))
    elif form == "bomber_pair":
        for i in range(2):
            lst.append(AirEnemy(world, eid, W / 2 + (i - 0.5) * 120, -40 - i * 20, "bomber", group=g, phase=i))
    elif form == "bomber_single":
        lst.append(AirEnemy(world, eid, rnd.uniform(70, W - 70), -40, "bomber", group=g))
    elif form in ("pass_single", "pass_pair"):
        n = 1 if form == "pass_single" else 2
        for i in range(n):
            x0 = rnd.uniform(30, W - 30)
            e = AirEnemy(world, eid, x0, -30 - i * 40, "pass", group=g)
            e.vx0 = (px - x0) / (H / e.speed + 0.1) * 0.6
            lst.append(e)
    elif form == "climb":
        e = AirEnemy(world, eid, max(20, min(W - 20, px + rnd.uniform(-20, 20))), H + 30, "climb", group=g)
        world.warn_x.append([e.x, 1.2])
        lst.append(e)
    for e in lst:
        world.enemies.append(e)
    world.groups[g] = len(lst)
    return lst
