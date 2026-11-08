"""Мелкие утилиты: цвета, математика, детерминированный шум."""
import math
import random


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def shade(c, f):
    """Осветлить (f>1) или затемнить (f<1) цвет."""
    if f >= 1.0:
        k = f - 1.0
        return tuple(int(clamp(x + (255 - x) * k, 0, 255)) for x in c[:3])
    return tuple(int(clamp(x * f, 0, 255)) for x in c[:3])


def mix(a, b, t):
    return tuple(int(lerp(a[i], b[i], t)) for i in range(3))


def hash2(x, y, seed=0):
    h = (x * 374761393 + y * 668265263 + seed * 982451653) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    """Гладкий value-noise для скалярных координат."""
    xi, yi = math.floor(x), math.floor(y)
    xf, yf = x - xi, y - yi
    u = xf * xf * (3 - 2 * xf)
    v = yf * yf * (3 - 2 * yf)
    a = hash2(xi, yi, seed)
    b = hash2(xi + 1, yi, seed)
    c = hash2(xi, yi + 1, seed)
    d = hash2(xi + 1, yi + 1, seed)
    return lerp(lerp(a, b, u), lerp(c, d, u), v)


def fbm(x, y, seed=0, octaves=3):
    s, amp, tot = 0.0, 1.0, 0.0
    for i in range(octaves):
        s += vnoise(x, y, seed + i * 17) * amp
        tot += amp
        x *= 2.03
        y *= 2.03
        amp *= 0.5
    return s / tot


def angle_to(x1, y1, x2, y2):
    return math.atan2(y2 - y1, x2 - x1)


def dist2(x1, y1, x2, y2):
    return (x2 - x1) ** 2 + (y2 - y1) ** 2


def fmt_money(v):
    s = f"{int(v):,}".replace(",", " ")
    return s


rng = random.Random()
