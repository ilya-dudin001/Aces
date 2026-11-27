"""VFX-менеджер боя: составные взрывы, частицы, искры, обломки, падающие самолёты.

Все объекты имеют интерфейс update(dt, scroll_v) / draw(surface) / dead и живут
в списках World.fx_air (над техникой) и World.fx_ground (на земле).
Тайминги — в секундах, поэтому анимация не зависит от FPS.

Взрыв собирается из слоёв (порядок важен для читаемости):
    1. вспышка (аддитивно, 2–3 кадра)        — мгновенная обратная связь
    2. огненный шар (вариант × поворот)      — основная форма
    3. ударная волна (для крупных)           — масштаб события
    4. искры и раскалённые обломки           — динамика
    5. клубы дыма, которые остаются дольше   — «послевкусие», не мешает игре
"""
import math
import random
import pygame

from .. import assets
from ..config import FIELD_W, H

ADD = pygame.BLEND_ADD


# ----------------------------------------------------------------------------
# базовые элементы
# ----------------------------------------------------------------------------
class Anim:
    """Покадровая анимация с движением, торможением и всплытием."""
    __slots__ = ("frames", "x", "y", "vx", "vy", "t", "dur", "dead", "ground", "add", "drag", "rise", "delay")

    def __init__(self, frames, x, y, dur, vx=0.0, vy=0.0, ground=False, add=False, drag=0.0, rise=0.0,
                 delay=0.0):
        self.frames = frames
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.t = 0.0
        self.dur = dur
        self.dead = False
        self.ground = ground
        self.add = add
        self.drag = drag
        self.rise = rise
        self.delay = delay

    def update(self, dt, scroll_v):
        if self.delay > 0:
            self.delay -= dt
            if self.ground:
                self.y += scroll_v * dt
            return
        self.t += dt
        if self.drag:
            k = max(0.0, 1 - self.drag * dt)
            self.vx *= k
            self.vy *= k
        self.x += self.vx * dt
        self.y += (self.vy - self.rise) * dt + (scroll_v * dt if self.ground else 0)
        if self.t >= self.dur:
            self.dead = True

    def draw(self, s):
        if self.delay > 0:
            return
        fr = self.frames
        f = fr[min(len(fr) - 1, int(self.t / self.dur * len(fr)))]
        pos = (int(self.x - f.get_width() / 2), int(self.y - f.get_height() / 2))
        if self.add:
            s.blit(f, pos, special_flags=ADD)
        else:
            s.blit(f, pos)


class Spark:
    """Раскалённая искра: отрезок по скорости, остывает от белого к красному."""
    __slots__ = ("x", "y", "vx", "vy", "t", "life", "dead", "cols", "ground")
    HOT = ((255, 255, 220), (255, 226, 120), (255, 160, 60), (200, 80, 40))
    COLD = ((235, 245, 255), (190, 215, 255), (140, 170, 220), (90, 110, 150))

    def __init__(self, x, y, vx, vy, life, cold=False, ground=False):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.t = 0.0
        self.life = life
        self.dead = False
        self.cols = Spark.COLD if cold else Spark.HOT
        self.ground = ground

    def update(self, dt, scroll_v):
        self.t += dt
        k = max(0.0, 1 - 3.2 * dt)
        self.vx *= k
        self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt + (scroll_v * dt if self.ground else 0)
        if self.t >= self.life:
            self.dead = True

    def draw(self, s):
        q = self.t / self.life
        c = self.cols[min(3, int(q * 4))]
        x0, y0 = int(self.x), int(self.y)
        x1, y1 = int(self.x - self.vx * 0.025), int(self.y - self.vy * 0.025)
        pygame.draw.line(s, c, (x0, y0), (x1, y1))


class Chunk:
    """Обломок: кусочек 1–3 px с вращением (меняет форму), может дымить."""
    __slots__ = ("x", "y", "vx", "vy", "t", "life", "dead", "col", "col2", "size", "trail", "tt", "fx", "ground")

    def __init__(self, fx, x, y, vx, vy, life, col, size=2, trail=False, ground=False):
        self.fx = fx
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.t = 0.0
        self.life = life
        self.dead = False
        self.col = col
        self.col2 = tuple(max(0, int(v * 0.6)) for v in col)
        self.size = size
        self.trail = trail
        self.tt = 0.0
        self.ground = ground

    def update(self, dt, scroll_v):
        self.t += dt
        k = max(0.0, 1 - 2.2 * dt)
        self.vx *= k
        self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt + scroll_v * dt * (0.6 if not self.ground else 1.0) * min(1.0, self.t * 2)
        if self.trail:
            self.tt -= dt
            if self.tt <= 0:
                self.tt = 0.05
                self.fx.append(Anim(assets.vfx["puff_tiny_dark"], self.x, self.y, 0.5, rise=8))
        if self.t >= self.life:
            self.dead = True

    def draw(self, s):
        x, y = int(self.x), int(self.y)
        sz = self.size if self.t < self.life * 0.7 else max(1, self.size - 1)
        ph = int(self.t * 14) % 2
        if sz <= 1:
            s.fill(self.col, (x, y, 1, 1))
        elif ph:
            s.fill(self.col, (x, y, sz, max(1, sz - 1)))
            s.fill(self.col2, (x, y + sz - 1, sz, 1))
        else:
            s.fill(self.col, (x, y, max(1, sz - 1), sz))
            s.fill(self.col2, (x + sz - 1, y, 1, sz))
        if self.trail and int(self.t * 20) % 2:
            s.fill((255, 200, 90), (x, y, 1, 1))


class Flash:
    """Аддитивная вспышка, гаснет ступенчато (3 уровня яркости)."""
    __slots__ = ("levels", "x", "y", "t", "dur", "dead", "ground")

    def __init__(self, levels, x, y, dur=0.12, ground=False):
        self.levels = levels
        self.x, self.y = x, y
        self.t = 0.0
        self.dur = dur
        self.dead = False
        self.ground = ground

    def update(self, dt, scroll_v):
        self.t += dt
        if self.ground:
            self.y += scroll_v * dt
        if self.t >= self.dur:
            self.dead = True

    def draw(self, s):
        f = self.levels[min(len(self.levels) - 1, int(self.t / self.dur * len(self.levels)))]
        s.blit(f, (int(self.x - f.get_width() / 2), int(self.y - f.get_height() / 2)), special_flags=ADD)


# ----------------------------------------------------------------------------
# падающий подбитый самолёт
# ----------------------------------------------------------------------------
class FallingWreck:
    """Сбитый самолёт: кувыркается, уменьшается (падает к земле), горит и дымит,
    затем — взрыв или всплеск в точке падения."""

    def __init__(self, world, img, x, y, vx, vy, dur=1.3, spin=None, heavy=False, fire=True):
        self.w = world
        from ..gfx.vfx import charred
        self.img = charred(img)
        self.fresh = img
        self._rot = {}
        self.x, self.y = x, y
        self.vx, self.vy = vx * 0.5, vy * 0.4
        self.t = 0.0
        self.dur = dur
        self.ang = 0.0
        self.spin = spin if spin is not None else random.choice((-1, 1)) * random.uniform(160, 320) / (2 if heavy else 1)
        self.dead = False
        self.heavy = heavy
        self.fire = fire
        self.st = 0.0
        self.ground = False

    def update(self, dt, scroll_v):
        self.t += dt
        k = self.t / self.dur
        self.ang += self.spin * dt
        self.vx *= max(0.0, 1 - 0.8 * dt)
        self.x += self.vx * dt
        # «уходит вниз»: в проекции сверху движется вместе с землёй
        self.y += (self.vy + scroll_v * k * 0.8) * dt
        self.st -= dt
        if self.st <= 0:
            self.st = 0.035 if self.heavy else 0.05
            fx = self.w.fx_air
            fx.append(Anim(assets.vfx["puff_dark"], self.x + random.uniform(-2, 2), self.y + random.uniform(-2, 2),
                           random.uniform(0.7, 1.1), vy=-scroll_v * 0.1, drag=1.0, rise=6))
            if self.fire and random.random() < 0.7:
                fx.append(Anim(assets.vfx["puff_fire"], self.x + random.uniform(-2, 2), self.y, 0.32,
                               vy=-10, drag=2.0))
        if self.t >= self.dur:
            self.dead = True
            impact(self.w, self.x, self.y, self.heavy)

    def draw(self, s):
        k = self.t / self.dur
        sc = 1 - 0.55 * k
        a = int(round(self.ang / 12)) * 12 % 360
        burnt = k > 0.12
        img = self._rot.get((a, burnt))
        if img is None:
            img = self._rot[(a, burnt)] = pygame.transform.rotate(self.img if burnt else self.fresh, a)
        w, h = img.get_size()
        sw, sh = max(2, int(w * sc)), max(2, int(h * sc))
        img = pygame.transform.scale(img, (sw, sh))
        s.blit(img, (int(self.x - sw / 2), int(self.y - sh / 2)))


def split_sprite(img):
    """Делит спрайт на две неравные части (обломанное крыло + фюзеляж)."""
    w, h = img.get_size()
    cut = int(w * random.uniform(0.3, 0.42))
    left = random.random() < 0.5
    a = pygame.Surface((w, h), pygame.SRCALPHA)
    b = pygame.Surface((w, h), pygame.SRCALPHA)
    if left:
        a.blit(img, (0, 0), (0, 0, cut, h))
        b.blit(img, (cut, 0), (cut, 0, w - cut, h))
        return a, b, -1
    a.blit(img, (w - cut, 0), (w - cut, 0, cut, h))
    b.blit(img, (0, 0), (0, 0, w - cut, h))
    return a, b, 1


# ----------------------------------------------------------------------------
# высокоуровневые события
# ----------------------------------------------------------------------------
SIZES = {
    # радиус огня, длительность, вспышка, кольцо, искры, обломки, дым
    "tiny": dict(dur=0.45, flash="flash_s", ring=None, sparks=4, chunks=2, puffs=1, puff="puff_dark"),
    "small": dict(dur=0.6, flash="flash_s", ring=None, sparks=8, chunks=5, puffs=3, puff="puff_dark"),
    "mid": dict(dur=0.85, flash="flash_m", ring="ring_m", sparks=12, chunks=9, puffs=5, puff="puff_big"),
    "big": dict(dur=1.15, flash="flash_l", ring="ring_l", sparks=18, chunks=14, puffs=8, puff="puff_big"),
    "huge": dict(dur=1.5, flash="flash_l", ring="ring_l", sparks=26, chunks=22, puffs=12, puff="puff_big"),
}


def surface_at(world, x, y):
    """'water' или 'land' под экранной точкой."""
    T = world.terrain
    wy = int(world.scroll + (H - y))
    mm = T.matmap
    if mm is None:
        return "land"
    iy = max(0, min(mm.shape[0] - 1, wy // 4))
    ix = max(0, min(mm.shape[1] - 1, int(x) // 4))
    return "water" if mm[iy, ix] == 1 else "land"


def explode(world, x, y, size="small", ground=False, fuel=False):
    fx = world.fx_air
    cfg = SIZES[size]
    V = assets.vfx
    fx.append(Flash(V[cfg["flash"]], x, y, 0.1 if size in ("tiny", "small") else 0.14, ground=ground))
    variants = V["fire_" + ("big" if size == "huge" else size)]
    if fuel:
        variants = V["fire_fuel"]
    fr = random.choice(variants)
    fx.append(Anim(fr, x, y, cfg["dur"] * (1.3 if fuel else 1.0), ground=ground, rise=0 if ground else 4))
    if size in ("big", "huge") or fuel:
        for _ in range(3 if size != "huge" else 6):
            a = random.uniform(0, math.tau)
            d = random.uniform(8, 20 if size == "big" else 34)
            fx.append(Anim(random.choice(V["fire_small"]), x + math.cos(a) * d, y + math.sin(a) * d,
                           0.6, ground=ground, delay=random.uniform(0.05, 0.35)))
    if cfg["ring"]:
        fx.append(Anim(V[cfg["ring"]], x, y, 0.35, ground=ground, add=True))
    n = cfg["sparks"]
    for _ in range(n):
        a = random.uniform(0, math.tau)
        v = random.uniform(70, 170) * (1.3 if size in ("big", "huge") else 1)
        fx.append(Spark(x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.18, 0.4), ground=ground))
    dark = (54, 52, 50) if not ground else (78, 64, 48)
    for i in range(cfg["chunks"]):
        a = random.uniform(0, math.tau)
        v = random.uniform(40, 120)
        hot = i % 3 == 0
        fx.append(Chunk(fx, x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.5, 1.0),
                        (255, 190, 80) if hot else dark, size=random.choice((1, 2, 2, 3)),
                        trail=hot and size in ("mid", "big", "huge"), ground=ground))
    for i in range(cfg["puffs"]):
        a = random.uniform(0, math.tau)
        d = random.uniform(0, 6 + n * 0.6)
        fx.append(Anim(V[cfg["puff"]], x + math.cos(a) * d, y + math.sin(a) * d, random.uniform(1.0, 1.8),
                       vx=math.cos(a) * 14, vy=math.sin(a) * 14, drag=1.2, rise=0 if ground else 5,
                       ground=ground, delay=cfg["dur"] * random.uniform(0.25, 0.6)))
    if ground:
        world.decals.append([V["scorch_l" if size in ("mid", "big", "huge") else "scorch_s"], y, x])
        for _ in range(cfg["chunks"] // 2):
            a = random.uniform(0, math.tau)
            v = random.uniform(30, 80)
            fx.append(Chunk(fx, x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.4, 0.8),
                            random.choice(((120, 96, 66), (90, 72, 52))), size=2, ground=True))


def water_burst(world, x, y, big=False):
    V = assets.vfx
    fx = world.fx_ground
    fx.append(Anim(V["splash_l" if big else "splash"], x, y, 0.9 if big else 0.7, ground=True))
    for _ in range(6 if big else 3):
        a = random.uniform(0, math.tau)
        d = random.uniform(2, 10)
        fx.append(Anim(V["puff_steam"], x + math.cos(a) * d, y + math.sin(a) * d, random.uniform(0.7, 1.2),
                       vx=math.cos(a) * 18, vy=math.sin(a) * 18, drag=1.5, ground=True,
                       delay=random.uniform(0.0, 0.2)))
    for _ in range(8 if big else 4):
        a = random.uniform(0, math.tau)
        v = random.uniform(40, 90)
        world.fx_air.append(Spark(x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.2, 0.35), cold=True,
                                  ground=True))


def impact(world, x, y, heavy=False):
    """Падение обломков на поверхность."""
    if not (-20 < y < H + 20 and -20 < x < FIELD_W + 20):
        return
    if surface_at(world, x, y) == "water":
        water_burst(world, x, y, heavy)
    else:
        explode(world, x, y, "mid" if heavy else "small", ground=True)
    world.shake(2 if not heavy else 4)


def air_kill(world, e, heavy=False):
    """Гибель воздушной цели: взрыв + падающий обломок(ки)."""
    spr = e.sprite.get(e.bank, 0)
    blown = getattr(e, "eid", "") == "v1" or (random.random() < 0.12 and not heavy)
    vx, vy = getattr(e, "vx", 0.0), getattr(e, "vy", 40.0)
    # обломки — первыми (ниже в списке = рисуются раньше), взрыв поверх них
    if blown:
        pass
    elif heavy or random.random() < 0.35:
        a, b, side = split_sprite(spr)
        world.fx_air.append(FallingWreck(world, b, e.x, e.y, vx, vy, 1.5 if heavy else 1.2, heavy=heavy))
        world.fx_air.append(FallingWreck(world, a, e.x + side * 6, e.y, vx + side * 50, vy,
                                         1.1 if heavy else 0.9, spin=side * 420, fire=False))
    else:
        world.fx_air.append(FallingWreck(world, spr, e.x, e.y, vx, vy, random.uniform(1.0, 1.4)))
    explode(world, e.x, e.y, "mid" if heavy else "small")
    if blown:
        explode(world, e.x + random.uniform(-5, 5), e.y + random.uniform(-5, 5), "tiny")
    if heavy:
        # цепочка вторичных взрывов по крылу (моторы, баки)
        hw = spr.get_width() * 0.32
        for k in range(3):
            ox = random.uniform(-hw, hw)
            oy = random.uniform(-6, 6)
            world.later(0.08 + k * 0.13, lambda ox=ox, oy=oy: explode(world, e.x + ox, e.y + oy + vy * 0.2,
                                                                      random.choice(("tiny", "small"))))


def hit(world, x, y, armored=False, big=False):
    """Попадание пули: искры + короткая вспышка (+ рикошет по броне)."""
    fx = world.fx_air
    V = assets.vfx
    fx.append(Flash(V["hit"], x + random.uniform(-1, 1), y + random.uniform(-1, 1), 0.06))
    n = 3 if armored else 2
    for _ in range(n):
        a = random.uniform(-math.pi, 0) if not armored else random.uniform(0, math.tau)
        v = random.uniform(60, 140)
        fx.append(Spark(x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.1, 0.22), cold=armored))
    if random.random() < 0.3:
        fx.append(Chunk(fx, x, y, random.uniform(-40, 40), random.uniform(-60, -10), 0.4,
                        (110, 110, 104), size=1))


def muzzle(fx, x, y):
    fx.append(Flash(assets.vfx["muzzle"], x, y, 0.05))


def damage_smoke(world, x, y, level):
    """level: 1 — светлый дым, 2 — чёрный дым, 3 — пожар."""
    V = assets.vfx
    fx = world.fx_air
    sv = -world.scroll_v * 0.15
    if level >= 3:
        fx.append(Anim(V["puff_fire"], x + random.uniform(-2, 2), y, 0.3, vy=sv + 20, drag=2))
    key = "puff_dark" if level >= 2 else "puff_grey"
    fx.append(Anim(V[key], x + random.uniform(-2, 2), y, random.uniform(0.6, 0.9), vy=sv + 30, drag=1.2, rise=4))
