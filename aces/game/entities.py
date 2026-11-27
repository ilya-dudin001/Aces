"""Игровые объекты: игрок, противники, снаряды, бонусы, эффекты."""
import math
import random
import pygame

from .. import assets, audio, data
from ..config import FIELD_W, H
from . import fire as F


# ======================================================================
# ЭФФЕКТЫ
# ======================================================================
class Effect:
    __slots__ = ("frames", "x", "y", "vx", "vy", "t", "fps", "dead", "ground", "loop", "life")

    def __init__(self, frames, x, y, fps=18, vx=0.0, vy=0.0, ground=False, life=None):
        self.frames, self.x, self.y, self.fps = frames, x, y, fps
        self.vx, self.vy = vx, vy
        self.t = 0.0
        self.dead = False
        self.ground = ground
        self.life = life

    def update(self, dt, scroll_v):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt + (scroll_v * dt if self.ground else 0)
        if int(self.t * self.fps) >= len(self.frames) or (self.life and self.t > self.life):
            self.dead = True

    def draw(self, s):
        i = min(len(self.frames) - 1, int(self.t * self.fps))
        f = self.frames[i]
        s.blit(f, (int(self.x - f.get_width() / 2), int(self.y - f.get_height() / 2)))


class Debris:
    __slots__ = ("x", "y", "vx", "vy", "col", "t", "life", "dead", "size")

    def __init__(self, x, y, col, speed=80, life=0.6, size=1):
        a = random.uniform(0, math.pi * 2)
        v = random.uniform(0.3, 1.0) * speed
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * v, math.sin(a) * v
        self.col = col
        self.t = 0.0
        self.life = life * random.uniform(0.6, 1.2)
        self.dead = False
        self.size = size

    def update(self, dt, scroll_v):
        self.t += dt
        self.vx *= 1 - 2.5 * dt
        self.vy *= 1 - 2.5 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.t > self.life:
            self.dead = True

    def draw(self, s):
        s.fill(self.col, (int(self.x), int(self.y), self.size, self.size))


class Text:
    """Всплывающая надпись (очки, «КРИТ!» и т.п.)."""
    __slots__ = ("txt", "x", "y", "t", "col", "dead", "big")

    def __init__(self, txt, x, y, col=(255, 230, 120), big=False):
        self.txt, self.x, self.y, self.col = txt, x, y, col
        self.t = 0.0
        self.dead = False
        self.big = big

    def update(self, dt, scroll_v):
        self.t += dt
        self.y -= 18 * dt
        if self.t > 0.9:
            self.dead = True

    def draw(self, s):
        from .. import font
        f = font.BIG if self.big else font.FONT
        if self.t < 0.75 or int(self.t * 20) % 2:
            f.draw(s, self.txt, self.x, self.y, self.col, align="center")


# ======================================================================
# СНАРЯДЫ ИГРОКА
# ======================================================================
class Bullet:
    __slots__ = ("x", "y", "vx", "vy", "dmg", "spr", "dead", "air", "ground", "pierce", "crit", "explosive",
                 "kind", "r", "target", "t", "hit", "homing", "turn")

    def __init__(self, x, y, ang, spd, dmg, kind="mg", air=True, ground=True):
        self.x, self.y = x, y
        self.vx = math.cos(ang) * spd
        self.vy = math.sin(ang) * spd
        self.dmg = dmg
        self.kind = kind
        self.spr = assets.bul.get(kind, assets.bul["mg"])
        if kind in ("mg", "mg2", "cannon", "rocket", "laser"):
            deg = -math.degrees(ang) - 90
            if abs(deg + 180) > 2:
                self.spr = assets.rotated(self.spr, deg, 6)
        self.dead = False
        self.air = air
        self.ground = ground
        self.pierce = 0
        self.crit = False
        self.explosive = False
        self.r = 3 if kind in ("mg", "mg2") else 4
        self.target = None
        self.t = 0.0
        self.hit = None
        self.homing = 0
        self.turn = 4.0

    def update(self, dt, world):
        self.t += dt
        if self.homing and self.kind != "rocket" and self.t > 0.05:
            # гироприцел: лёгкая подводка к ближайшей цели впереди
            best, bd = None, 70 ** 2
            for e in world.enemies:
                if e.dead or e.y > self.y:
                    continue
                d = (e.x - self.x) ** 2 + ((e.y - self.y) * 0.5) ** 2
                if d < bd:
                    best, bd = e, d
            if best is not None:
                self.vx += max(-1, min(1, (best.x - self.x) / 20)) * 260 * self.homing * dt
        if self.kind == "rocket":
            tg = self.target
            if tg is not None and not tg.dead and self.t > 0.12:
                a = math.atan2(tg.y - self.y, tg.x - self.x)
                cur = math.atan2(self.vy, self.vx)
                da = (a - cur + math.pi) % (math.pi * 2) - math.pi
                cur += max(-self.turn * dt, min(self.turn * dt, da))
                spd = min(330, math.hypot(self.vx, self.vy) + 380 * dt)
                self.vx, self.vy = math.cos(cur) * spd, math.sin(cur) * spd
                self.spr = assets.rotated(assets.bul["rocket"], -math.degrees(cur) - 90, 10)
            if random.random() < 0.6:
                world.fx_air.append(Effect(assets.smoke_light, self.x - self.vx * 0.02, self.y - self.vy * 0.02,
                                           fps=14))
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.y < -12 or self.y > H + 12 or self.x < -12 or self.x > FIELD_W + 12:
            self.dead = True

    def draw(self, s):
        if self.kind in ("mg", "mg2", "cannon", "rocket"):
            g = assets.vfx["glow_y"]
            s.blit(g, (int(self.x - g.get_width() / 2), int(self.y - g.get_height() / 2) - 1),
                   special_flags=pygame.BLEND_ADD)
        s.blit(self.spr, (int(self.x - self.spr.get_width() / 2), int(self.y - self.spr.get_height() / 2)))


class Bomb:
    def __init__(self, x, y, dmg, radius=22):
        self.x, self.y = x, y
        self.dmg = dmg
        self.t = 0.0
        self.dur = 0.55
        self.dead = False
        self.radius = radius
        self.napalm = 0

    def update(self, dt, world):
        self.t += dt
        self.y -= 40 * dt
        self.y += world.scroll_v * dt * 0.5
        if self.t >= self.dur:
            self.dead = True
            if self.napalm:
                world.fires.append(FireArea(world, self.x, self.y, self.napalm))
                audio.play("boom")
            else:
                world.ground_blast(self.x, self.y, self.radius, self.dmg)

    def draw(self, s):
        k = 1 - self.t / self.dur * 0.55
        spr = assets.bul["bomb"]
        w, h = max(1, int(spr.get_width() * k)), max(1, int(spr.get_height() * k))
        sc = pygame.transform.scale(spr, (w, h))
        s.blit(sc, (int(self.x - w / 2), int(self.y - h / 2)))


class FireArea:
    """Горящий напалм на земле: урон наземным целям в радиусе."""

    def __init__(self, world, x, y, dps):
        self.w = world
        self.x = x
        self.wy = world.scroll + (H - y)
        self.dps = dps
        self.t = 0.0
        self.dead = False
        self.r = 30

    def update(self, dt):
        self.t += dt
        y = self.w.sy(self.wy)
        if random.random() < 0.7:
            a = random.uniform(0, math.pi * 2)
            rr = random.uniform(0, self.r)
            self.w.fx_air.append(Effect(assets.explosions["tiny"], self.x + math.cos(a) * rr * 1.2,
                                        y + math.sin(a) * rr * 0.7, fps=16, ground=True))
        for g in self.w.ground:
            if not g.dead and (g.x - self.x) ** 2 + (g.y - y) ** 2 < (self.r + g.r) ** 2:
                g.damage(self.dps * dt, silent=True)
        b = self.w.boss
        if b is not None and b.ground and b.hit_test(self.x, y, self.r) is not None:
            b.damage(self.dps * dt * 0.5, silent=True)
        if self.t > 3.0:
            self.dead = True


# ======================================================================
# БОНУСЫ
# ======================================================================
class Pickup:
    def __init__(self, kind, x, y, value=0):
        self.kind, self.x, self.y = kind, x, y
        self.value = value
        self.vx = random.uniform(-30, 30)
        self.vy = random.uniform(-50, -10)
        self.t = random.uniform(0, 1)
        self.dead = False
        self.frames = assets.pickups[kind]

    def update(self, dt, world):
        self.t += dt
        p = world.player
        rad = world.lo.magnet
        if p.alive and (self.x - p.x) ** 2 + (self.y - p.y) ** 2 < rad * rad:
            a = math.atan2(p.y - self.y, p.x - self.x)
            sp = 260
            self.vx += math.cos(a) * sp * dt * 6
            self.vy += math.sin(a) * sp * dt * 6
            m = math.hypot(self.vx, self.vy)
            if m > sp:
                self.vx, self.vy = self.vx / m * sp, self.vy / m * sp
        else:
            self.vx *= 1 - 2 * dt
            self.vy += (30 - self.vy) * 2 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.x = max(6, min(FIELD_W - 6, self.x))
        if self.y > H + 12:
            self.dead = True

    def draw(self, s):
        f = self.frames[int(self.t * 10) % len(self.frames)]
        s.blit(f, (int(self.x - f.get_width() / 2), int(self.y - f.get_height() / 2)))


# ======================================================================
# ВОЗДУШНЫЙ ПРОТИВНИК
# ======================================================================
class AirEnemy:
    is_air = True

    def __init__(self, world, eid, x, y, move, **kw):
        d = data.AIR[eid]
        self.world = world
        self.eid = eid
        self.d = d
        self.x, self.y = x, y
        self.move = move
        self.kw = kw
        self.sprite = assets.enemy(eid, world.theater)
        self.hp = self.max_hp = d["hp"] * world.diff["hp"] * world.hp_scale
        self.r = d["r"]
        self.speed = d["speed"] * kw.get("spd", 1.0)
        self.t = 0.0
        self.dead = False
        self.escaped = False
        self.flash = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.bank = 0
        self.burn = 0.0
        self.burn_dps = 0.0
        lo, hi = d["cd"]
        self.cd = random.uniform(lo, hi) * 0.6 / world.diff["fire"] + world.lo.first_delay
        self.target_mark = False
        self.group = kw.get("group")
        self.heavy = d.get("heavy", False)
        self.armored = False
        self.x0, self.y0 = x, y
        self.dir = kw.get("dir", 1)
        self.stop_y = kw.get("stop_y", random.uniform(50, 120))
        self.phase = kw.get("phase", 0.0)
        self.smoke_t = 0.0
        self.fast = eid in ("me262", "me163")

    def update(self, dt):
        w = self.world
        self.t += dt
        t = self.t
        px, py = self.x, self.y
        sp = self.speed
        m = self.move
        if m == "dive":
            self.y += sp * dt
            self.x = self.x0 + math.sin(t * 1.6 + self.phase) * self.kw.get("amp", 12)
        elif m == "swoop":
            self.y += sp * dt * 0.9
            k = min(1.0, t * 0.55)
            self.x = self.x0 + self.dir * (1 - math.cos(k * math.pi)) * self.kw.get("amp", 60)
        elif m == "side":
            self.x += self.dir * sp * dt
            self.y = self.y0 + math.sin(t * 1.4 + self.phase) * 14 + t * 12
        elif m == "strafe":
            if self.y < self.stop_y and t < 4:
                self.y += sp * dt
            elif t < self.kw.get("hold", 3.5):
                self.x += math.sin(t * 1.3 + self.phase) * 22 * dt
                self.y += 6 * dt
            else:
                self.y += sp * 1.4 * dt
        elif m == "bomber":
            self.y += sp * dt
            self.x += math.sin(t * 0.5 + self.phase) * 6 * dt
        elif m == "pass":
            self.x += self.vx0 * dt if hasattr(self, "vx0") else 0
            self.y += sp * dt
        elif m == "climb":
            if t < 1.2:
                self.y = H + 30
            else:
                self.y -= sp * dt
        elif m == "loop":
            if t < 1.2:
                self.y += sp * dt
            elif t < 1.2 + math.pi * 2 / 2.2:
                a = (t - 1.2) * 2.2
                self.x += math.cos(a) * sp * dt * self.dir
                self.y += math.sin(a) * sp * dt * 0.6 + 10 * dt
            else:
                self.y += sp * 1.2 * dt
        self.vx = (self.x - px) / max(dt, 1e-4)
        self.vy = (self.y - py) / max(dt, 1e-4)
        self.bank = -1 if self.vx < -25 else (1 if self.vx > 25 else 0)
        # Огонь
        self.cd -= dt
        if self.cd <= 0:
            lo, hi = self.d["cd"]
            self.cd = random.uniform(lo, hi) / w.fire_mult()
            if 8 < self.y < H * 0.72 and 4 < self.x < FIELD_W - 4 and self.d["fire"]:
                F.fire(w, self.x, self.y + self.r * 0.6, self.d["fire"])
                audio.play("enemy_shot", 0.5)
        if self.flash > 0:
            self.flash -= dt
        if self.burn > 0:
            self.burn -= dt
            self.damage(self.burn_dps * dt, silent=True)
        # Дым при повреждениях
        frac = self.hp / self.max_hp
        if frac < 0.6:
            self.smoke_t -= dt
            if self.smoke_t <= 0:
                lvl = 3 if frac < 0.22 else (2 if frac < 0.42 else 1)
                self.smoke_t = (0.11, 0.08, 0.05)[lvl - 1]
                from . import vfx
                ex, ey = random.choice(self.sprite.engines) if self.sprite.engines else (0, 0)
                vfx.damage_smoke(w, self.x + ex, self.y + ey * 0.5 - self.r * 0.2, lvl)
        if m == "climb":
            if self.y < -40 and t > 1.5:
                self.dead = self.escaped = True
        elif self.y > H + 50 or self.x < -70 or self.x > FIELD_W + 70 or self.y < -200:
            self.dead = True
            self.escaped = True

    def damage(self, v, silent=False):
        if self.dead:
            return False
        self.hp -= v
        if not silent:
            self.flash = 0.05
        if self.hp <= 0:
            self.dead = True
            self.world.on_kill(self)
            return True
        return False

    def draw_shadow(self, s, off):
        sh = self.sprite.shadow
        s.blit(sh, (int(self.x - sh.get_width() / 2 + off[0]), int(self.y - sh.get_height() / 2 + off[1])))

    def draw(self, s):
        img = self.sprite.get(self.bank, int(self.t * 30))
        if self.flash > 0:
            if not self.heavy:
                img = self.sprite.flash[0]
            elif int(self.t * 30) % 3 == 0:
                img = assets.tint_of(img)
        s.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))
        if self.burn > 0 and int(self.t * 20) % 2:
            s.fill((255, 160, 40), (int(self.x + random.uniform(-4, 4)), int(self.y), 2, 2))


# ======================================================================
# НАЗЕМНЫЙ / МОРСКОЙ ПРОТИВНИК
# ======================================================================
def hull_sprites(kind, th):
    """(корпус, корпус-кадр2, турель, смещение турели) для наземной цели."""
    g = assets.g
    turret, off = None, 0
    hull2 = None
    if kind in ("tank", "tiger"):
        heavy = kind == "tiger"
        hull = g("tank_hull", th, heavy, 0)
        hull2 = g("tank_hull", th, heavy, 1)
        turret = g("tank_turret", th, heavy)
    elif kind == "truck":
        hull = g("truck", th, "truck")
    elif kind == "halftrack":
        hull = g("truck", th, "halftrack")
    elif kind == "flak":
        hull = g("flak_base", th)
        turret = g("flak_gun", th)
    elif kind == "bunker":
        hull = g("bunker", th)
        turret = g("bunker_gun")
        off = -3
    elif kind in ("destroyer", "cargo", "sboat"):
        hull = g("ship", kind)
        if kind == "destroyer":
            turret = g("ship_turret", 1)
    elif kind == "loco":
        hull = g("train_car", "loco")
    elif kind == "boxcar":
        hull = g("train_car", random.choice(("box", "flat")))
    elif kind == "flakcar":
        hull = g("train_car", "flak")
        turret = g("flak_gun", th)
    elif kind == "factory":
        hull = g("factory")
    elif kind == "hangar":
        hull = g("hangar")
    elif kind == "fuel":
        hull = g("fuel_tanks")
    else:
        hull = g("radar")
    return hull, hull2 or hull, turret, off


def prewarm(kinds, th):
    """Заранее строит спрайты и обломки, чтобы не было рывков в бою."""
    for k in kinds:
        variants = [("box",), ("flat",)] if k == "boxcar" else [None]
        for _ in variants:
            hull, hull2, tur, _o = hull_sprites(k, th)
            assets.wreck_of(hull)
            if tur is not None:
                assets.wreck_of(tur)
    if "boxcar" in kinds:
        assets.wreck_of(assets.g("train_car", "box"))
        assets.wreck_of(assets.g("train_car", "flat"))


class GroundUnit:
    is_air = False

    def __init__(self, world, kind, x, wy, angle=180.0, speed=0.0, follow=None, theater="grey"):
        d = data.GROUND[kind]
        self.world = world
        self.kind = kind
        self.d = d
        self.x = x
        self.wy = wy
        self.angle = angle
        self.speed = speed
        self.follow = follow  # массив x(wy) — едем вдоль дороги/рельсов
        self.hp = self.max_hp = d["hp"] * world.diff["hp"] * world.hp_scale
        self.r = d["r"]
        self.dead = False
        self.escaped = False
        self.flash = 0.0
        self.t = random.uniform(0, 3)
        lo, hi = d["cd"]
        self.cd = random.uniform(lo, hi) / world.diff["fire"] + world.lo.first_delay
        self.target_mark = False
        self.turret = None
        self.turret_angle = angle
        self.turret_off = 0
        self.heavy = kind in ("destroyer", "cargo", "factory", "tiger")
        self.armored = d.get("armored", False)
        self.burn = 0.0
        self.burn_dps = 0.0
        self.wake = kind in ("destroyer", "cargo", "sboat")
        self.group = None
        self.fast = False
        self.hull, self.hull2, self.turret, self.turret_off = hull_sprites(kind, theater)
        if kind == "destroyer":
            self.turrets = [(0, -30), (0, 32)]
        self.static_bld = kind in ("factory", "hangar", "fuel", "radar", "bunker", "flak")

    @property
    def y(self):
        return self.world.sy(self.wy)

    def update(self, dt):
        w = self.world
        self.t += dt
        if self.speed:
            if self.follow is not None:
                self.wy += self.speed * dt
                i = int(self.wy)
                if 1 <= i < len(self.follow) - 1:
                    self.x = float(self.follow[i])
                    slope = (self.follow[i + 1] - self.follow[i - 1]) / 2
                    base = math.degrees(math.atan2(-slope, 1))
                    self.angle = base if self.speed > 0 else base + 180
            else:
                a = math.radians(self.angle)
                self.x += -math.sin(a) * self.speed * dt
                self.wy += math.cos(a) * self.speed * dt
            funnels = {"destroyer": (1, 11), "cargo": (21,)}.get(self.kind)
            if funnels and random.random() < 0.18:
                fx_, fy_ = self._rot(0, random.choice(funnels))
                w.fx_air.append(Effect(assets.vfx["puff_grey"], fx_, fy_, fps=7, vy=-6, ground=True))
            if self.wake and random.random() < 0.5:
                w.fx_ground.append(Effect(assets.splash, self.x + random.uniform(-3, 3), self.y + random.uniform(-6, 6),
                                          fps=10, ground=True))
        y = self.y
        if self.turret is not None:
            target = math.degrees(math.atan2(-(w.player.x - self.x), -(w.player.y - y)))
            da = (target - self.turret_angle + 180) % 360 - 180
            self.turret_angle += max(-120 * dt, min(120 * dt, da))
        self.cd -= dt
        if self.cd <= 0:
            lo, hi = self.d["cd"]
            self.cd = random.uniform(lo, hi) / w.fire_mult()
            if self.d["fire"] and 6 < y < H * 0.8 and w.player.alive:
                if self.kind == "destroyer":
                    for ox, oy in self.turrets:
                        tx, ty = self._rot(ox, oy)
                        F.fire(w, tx, ty, "ship")
                else:
                    a = math.radians(self.turret_angle)
                    mx = self.x - math.sin(a) * 9
                    my = y - math.cos(a) * 9
                    F.fire(w, mx, my, self.d["fire"])
                    w.fx_air.append(Effect([assets.bul["muzzle"]], mx, my, fps=20))
                audio.play("enemy_shot", 0.4)
        if self.flash > 0:
            self.flash -= dt
        if self.burn > 0:
            self.burn -= dt
            self.damage(self.burn_dps * dt, silent=True)
        if y > H + 120 or y < -400:
            self.dead = True
            self.escaped = True

    def _rot(self, ox, oy):
        a = math.radians(self.angle)
        ca, sa = math.cos(a), math.sin(a)
        return self.x + ox * ca + oy * sa, self.y - ox * sa + oy * ca

    def damage(self, v, silent=False):
        if self.dead:
            return False
        self.hp -= v
        if not silent:
            self.flash = 0.05
        if self.hp <= 0:
            self.dead = True
            self.world.on_kill(self)
            return True
        return False

    def draw(self, s):
        y = self.y
        hull = self.hull2 if (self.speed and int(self.t * 8) % 2) else self.hull
        if self.flash > 0:
            hull = assets.tint_of(hull) if self.heavy else assets.flash_of(hull)
        img = assets.rotated(hull, self.angle, 6) if self.angle % 360 else hull
        s.blit(img, (int(self.x - img.get_width() / 2), int(y - img.get_height() / 2)))
        if self.turret is not None:
            tur = assets.rotated(self.turret, self.turret_angle, 8)
            if self.kind == "destroyer":
                for ox, oy in self.turrets:
                    tx, ty = self._rot(ox, oy)
                    s.blit(tur, (int(tx - tur.get_width() / 2), int(ty - tur.get_height() / 2)))
            else:
                s.blit(tur, (int(self.x - tur.get_width() / 2), int(y + self.turret_off - tur.get_height() / 2)))


class Wreck:
    """Обломки наземной цели, остающиеся на земле."""

    def __init__(self, world, unit):
        self.world = world
        self.wy = unit.wy
        self.x = unit.x
        img = assets.wreck_of(unit.hull)
        self.img = assets.rotated(img, unit.angle, 6) if unit.angle % 360 else img
        self.dead = False
        self.t = 0.0
        self.smoke = 4.0

    def update(self, dt):
        self.t += dt
        y = self.world.sy(self.wy)
        if self.t < self.smoke and random.random() < 0.25:
            self.world.fx_air.append(Effect(assets.smoke, self.x + random.uniform(-4, 4), y + random.uniform(-4, 4),
                                            fps=6, vy=-14, ground=True))
        if y > H + 120:
            self.dead = True

    def draw(self, s):
        y = self.world.sy(self.wy)
        s.blit(self.img, (int(self.x - self.img.get_width() / 2), int(y - self.img.get_height() / 2)))
