"""Паттерны огня противника."""
import math
import random

from .. import assets


class EBullet:
    __slots__ = ("x", "y", "vx", "vy", "r", "frames", "t", "dead", "dmg", "accel")

    def __init__(self, x, y, vx, vy, kind="e_small", dmg=8, accel=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.frames = assets.bul[kind]
        self.r = {"e_small": 2.2, "e_mid": 3.0, "e_big": 4.0, "e_shell": 2.2, "e_needle": 1.6}[kind]
        self.t = 0.0
        self.dead = False
        self.dmg = dmg
        self.accel = accel

    def update(self, dt):
        self.t += dt
        if self.accel:
            k = 1 + self.accel * dt
            self.vx *= k
            self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt

    def sprite(self):
        return self.frames[int(self.t * 10) % len(self.frames)]


def _aim(w, x, y):
    p = w.player
    tx, ty = p.x, p.y
    alt = w.objective.enemy_targets() if w.objective else []
    if alt and random.random() < 0.35:
        t = random.choice(alt)
        tx, ty = t.x, t.y
    noise = w.lo.aim_noise + (w.weather.aim_noise() if w.weather else 0)
    return math.atan2(ty - y, tx - x) + (random.gauss(0, noise) if noise else 0)


def shoot(w, x, y, ang, spd, kind="e_small", dmg=8, accel=0.0):
    if w.lo.jam and random.random() < w.lo.jam:
        return
    spd *= w.bullet_speed
    w.ebullets.append(EBullet(x, y, math.cos(ang) * spd, math.sin(ang) * spd, kind, dmg * w.diff["dmg"], accel))


def fire(w, x, y, pattern, power=1.0):
    """Выполняет паттерн огня из точки (x, y)."""
    if pattern is None or not w.player.alive:
        return
    a = _aim(w, x, y)
    if pattern == "aimed1":
        shoot(w, x, y, a, 105, "e_small", 8)
    elif pattern == "spread3":
        for k in (-1, 0, 1):
            shoot(w, x, y, a + k * 0.24, 100, "e_small", 8)
    elif pattern == "spread5":
        for k in range(-2, 3):
            shoot(w, x, y, a + k * 0.2, 95, "e_mid", 10)
    elif pattern == "burst":
        for i in range(3):
            w.later(i * 0.12, lambda x=x, y=y: shoot(w, x, y, _aim(w, x, y), 125, "e_small", 7))
    elif pattern == "fan5":
        for k in range(-2, 3):
            shoot(w, x, y, math.pi / 2 + k * 0.28, 95, "e_mid", 10)
    elif pattern == "ring":
        off = random.random()
        for k in range(12):
            shoot(w, x, y, off + k * math.pi * 2 / 12, 70, "e_mid", 10)
    elif pattern == "ring8":
        off = random.random()
        for k in range(8):
            shoot(w, x, y, off + k * math.pi * 2 / 8, 80, "e_small", 8)
    elif pattern == "needles":
        for k in (-1, 1):
            shoot(w, x + k * 4, y, a + k * 0.05, 175, "e_needle", 9)
    elif pattern == "shell":
        shoot(w, x, y, a, 85, "e_shell", 12)
    elif pattern == "shell3":
        for k in (-1, 0, 1):
            shoot(w, x, y, a + k * 0.16, 85, "e_shell", 12)
    elif pattern == "flak":
        for i in range(3):
            w.later(i * 0.1, lambda x=x, y=y: shoot(w, x, y, _aim(w, x, y) + random.uniform(-0.12, 0.12),
                                                    150, "e_small", 7))
    elif pattern == "ship":
        if random.random() < 0.5:
            for k in (-1, 0, 1):
                shoot(w, x, y, a + k * 0.18, 90, "e_mid", 10)
        else:
            off = random.random()
            for k in range(8):
                shoot(w, x, y, off + k * math.pi / 4, 75, "e_small", 8)
    # ---- паттерны боссов ----
    elif pattern == "b_spiral":
        base = w.t * 2.6
        for k in range(4):
            shoot(w, x, y, base + k * math.pi / 2, 85, "e_mid", 10)
    elif pattern == "b_ring16":
        off = random.random()
        for k in range(16):
            shoot(w, x, y, off + k * math.pi * 2 / 16, 75, "e_big", 12)
    elif pattern == "b_wall":
        for k in range(-4, 5):
            shoot(w, x, y, math.pi / 2 + k * 0.12, 70 + abs(k) * 4, "e_mid", 10)
    elif pattern == "b_aimed5":
        for k in range(-2, 3):
            shoot(w, x, y, a + k * 0.1, 140, "e_small", 9)
    elif pattern == "b_stream":
        for i in range(6):
            w.later(i * 0.08, lambda x=x, y=y: shoot(w, x, y, _aim(w, x, y), 160, "e_needle", 8))
    elif pattern == "b_shells":
        for k in range(-1, 2):
            shoot(w, x, y, a + k * 0.3, 70, "e_big", 14, accel=0.6)
    elif pattern == "b_cross":
        off = w.t
        for k in range(6):
            shoot(w, x, y, off + k * math.pi / 3, 100, "e_mid", 10)
            shoot(w, x, y, -off + k * math.pi / 3, 70, "e_small", 8)
