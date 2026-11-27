"""Библиотека спрайтов визуальных эффектов (numpy).

Каждый эффект строится как поле значений (жар, плотность, яркость), затем
квантуется в ограниченную палитру с упорядоченным дизерингом Байера —
так эффекты остаются пиксель-артом, без размытых градиентов.

Генераторы:
    fireball_frames   — огненный шар со «облаками-лепестками», переходит в дым
    flash_sprite      — ослепительная вспышка (рисуется аддитивно)
    ring_frames       — ударная волна
    puff_frames       — клуб дыма / пыли / пара с освещением сверху-слева
    splash_frames     — всплеск воды (вид сверху: столб пены + кольцо брызг)
    glow_sprite       — мягкий ореол для трассеров и вспышек (аддитивно)
    spark_sprite      — четырёхлучевая искра
    enemy_shot_frames — вражеский снаряд: белое ядро, яркий ободок, тёмный контур
    scorch            — выжженное пятно на земле
"""
import math
import numpy as np
import pygame

from . import palette as P

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0


# ----------------------------------------------------------------------------
# служебное
# ----------------------------------------------------------------------------
def _hash(xi, yi, seed):
    h = (xi.astype(np.int64) * 374761393 + yi.astype(np.int64) * 668265263 + seed * 982451653) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def _vnoise(x, y, seed=0):
    xi = np.floor(x)
    yi = np.floor(y)
    xf = (x - xi).astype(np.float32)
    yf = (y - yi).astype(np.float32)
    u = xf * xf * (3 - 2 * xf)
    v = yf * yf * (3 - 2 * yf)
    xi = xi.astype(np.int64)
    yi = yi.astype(np.int64)
    a = _hash(xi, yi, seed)
    b = _hash(xi + 1, yi, seed)
    c = _hash(xi, yi + 1, seed)
    d = _hash(xi + 1, yi + 1, seed)
    return (a + (b - a) * u) + ((c + (d - c) * u) - (a + (b - a) * u)) * v


def _fbm(x, y, seed=0, octaves=3):
    s = np.zeros_like(x, dtype=np.float32)
    amp, tot = 1.0, 0.0
    for i in range(octaves):
        s += _vnoise(x, y, seed + i * 31) * amp
        tot += amp
        x = x * 2.03
        y = y * 2.03
        amp *= 0.5
    return s / tot


def _grid(S):
    Y, X = np.mgrid[0:S, 0:S].astype(np.float32)
    return X, Y, BAYER[Y.astype(np.int32) % 4, X.astype(np.int32) % 4]


def _surf_rgba(rgb, alpha):
    """rgb (h,w,3) uint8 + alpha (h,w) uint8 -> Surface SRCALPHA."""
    h, w = alpha.shape
    arr = np.dstack([rgb, alpha[..., None]]).astype(np.uint8)
    s = pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (w, h), "RGBA")
    try:
        return s.convert_alpha()
    except pygame.error:
        return s.copy()


def _surf_rgb(rgb):
    """Непрозрачная поверхность для аддитивного наложения (чёрный = пусто)."""
    h, w = rgb.shape[:2]
    s = pygame.image.frombuffer(np.ascontiguousarray(rgb.astype(np.uint8)).tobytes(), (w, h), "RGB")
    try:
        return s.convert()
    except pygame.error:
        return s.copy()


def _ramp(cols, v, th, dither=0.9):
    """v∈[0,1] (0 — первый цвет) -> индексы палитры с дизерингом."""
    cols = np.array(cols, dtype=np.uint8)
    n = len(cols)
    f = np.clip(v, 0, 1) * (n - 1) + (th - 0.5) * dither
    return cols[np.clip(np.round(f), 0, n - 1).astype(np.int32)]


# ----------------------------------------------------------------------------
# огненный шар
# ----------------------------------------------------------------------------
def fireball_frames(R, n=12, seed=1, smoke=P.SMOKE_DARK, hot=1.0):
    """Кадры взрыва радиуса R. hot>1 — дольше держится пламя (топливо)."""
    rng = np.random.default_rng(seed)
    S = int(R * 2.6) + 4
    c = S / 2
    X, Y, th = _grid(S)
    # «Лепестки» — несколько шаров, которые раздуваются с разной скоростью
    lobes = []
    k = 5 + int(R / 6)
    for i in range(k):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0.0, 0.55) * R
        lobes.append((c + math.cos(a) * d, c + math.sin(a) * d, rng.uniform(0.45, 0.8) * R, rng.uniform(0.7, 1.3)))
    frames = []
    for i in range(n):
        t = i / max(1, n - 1)
        grow = 1 - (1 - min(1.0, t * 1.5)) ** 2.2  # быстрый рост, плавное торможение
        field = np.full((S, S), -4.0, np.float32)
        for lx, ly, lr, sp in lobes:
            rr = lr * (0.3 + 0.8 * grow ** sp)
            # лепестки уходят наружу и чуть вверх (горячий воздух)
            ox = (lx - c) * (1 + 0.45 * t)
            oy = (ly - c) * (1 + 0.45 * t) - t * R * 0.2
            dd = np.hypot(X + 0.5 - c - ox, Y + 0.5 - c - oy) / rr
            field = np.maximum(field, 1 - dd)
        nz = _fbm(X / max(2.0, R * 0.25) + t * 1.7, Y / max(2.0, R * 0.25) - t * 1.1, seed + 7, 3)
        field = field + (nz - 0.5) * 0.32
        mask = field > 0.03
        # жар: ядро остывает со временем, края раньше
        cool = min(1.3, t * 1.55 / hot)
        heat = field * 1.5 + 0.25 - cool * 1.3 + (nz - 0.5) * 0.3
        rgb = np.zeros((S, S, 3), np.uint8)
        fire = mask & (heat > 0.18)
        fv = 1 - np.clip((heat - 0.18) / 0.95, 0, 1)
        rgb[fire] = _ramp(P.FIRE, fv, th, 0.7)[fire]
        sm = mask & ~fire
        # освещение дыма: сверху-слева светлее
        lx = ((X + 0.5 - c) + (Y + 0.5 - c)) / (R * 2.0)
        sv = 0.35 + lx * 1.1 - field * 0.35 + (nz - 0.5) * 0.5
        rgb[sm] = _ramp(smoke, sv, th, 0.7)[sm]
        ember = sm & (heat > 0.02) & (t < 0.7)
        rgb[ember] = P.FIRE[5]
        # растворение: дизерингом «выедаем» пиксели к концу жизни
        fade = max(0.0, (t - 0.5) / 0.5)
        alpha = np.zeros((S, S), np.uint8)
        keep = mask & ((field + 0.28 - fade * 1.25) > th * 0.55)
        alpha[keep] = 255
        alpha[keep & sm] = int(255 - 70 * fade)
        frames.append(_surf_rgba(rgb, alpha))
    return frames


# ----------------------------------------------------------------------------
# вспышки, кольца, ореолы, искры
# ----------------------------------------------------------------------------
def flash_sprite(R, rays=8, seed=0, col=(255, 236, 170)):
    """Аддитивная вспышка с лучами. Возвращает RGB Surface (чёрный = нет света)."""
    S = int(R * 2) + 3
    c = S / 2
    X, Y, th = _grid(S)
    dx, dy = X + 0.5 - c, Y + 0.5 - c
    d = np.hypot(dx, dy) / R
    a = np.arctan2(dy, dx)
    ray = np.abs(np.cos(a * rays / 2)) ** 14 * (1 - d) * 0.9
    core = np.clip(1.15 - d * 1.6, 0, 1)
    v = np.clip(core + np.clip(ray, 0, 1) + np.clip(0.55 - d, 0, 1) * 0.6, 0, 1.2)
    v = np.where(v + (th - 0.5) * 0.18 > 0.08, v, 0)
    q = np.round(np.clip(v, 0, 1) * 5) / 5  # 6 уровней — пиксельные «ступени»
    rgb = np.zeros((S, S, 3), np.float32)
    base = np.array(col, np.float32)
    white = np.array((255, 255, 255), np.float32)
    k = np.clip((q - 0.6) / 0.4, 0, 1)[..., None]
    rgb = (base * (1 - k) + white * k) * q[..., None]
    return _surf_rgb(np.clip(rgb, 0, 255))


def glow_sprite(R, col):
    """Мягкий круглый ореол (аддитивно)."""
    S = int(R * 2) + 1
    c = S / 2
    X, Y, th = _grid(S)
    d = np.hypot(X + 0.5 - c, Y + 0.5 - c) / R
    v = np.clip(1 - d, 0, 1) ** 1.6
    v = np.round(v * 4 + (th - 0.5) * 0.6) / 4
    rgb = np.array(col, np.float32)[None, None, :] * np.clip(v, 0, 1)[..., None]
    return _surf_rgb(np.clip(rgb, 0, 255))


def ring_frames(R, n=7, col=(255, 240, 200), width=1.6):
    """Ударная волна: тонкое кольцо, расширяется и тает (аддитивно)."""
    frames = []
    S = int(R * 2) + 5
    c = S / 2
    X, Y, th = _grid(S)
    d = np.hypot(X + 0.5 - c, Y + 0.5 - c)
    for i in range(n):
        t = (i + 1) / n
        r = R * (0.25 + 0.75 * (1 - (1 - t) ** 2))
        band = np.clip(1 - np.abs(d - r) / width, 0, 1)
        k = (1 - t) ** 1.2
        v = band * k
        v = np.where(v > th * 0.5 + 0.05, np.round(v * 3) / 3, 0)
        rgb = np.array(col, np.float32)[None, None, :] * v[..., None]
        frames.append(_surf_rgb(np.clip(rgb, 0, 255)))
    return frames


def spark_sprite(L=3, col=(255, 240, 180)):
    S = L * 2 + 1
    rgb = np.zeros((S, S, 3), np.float32)
    c = L
    for k in range(-L, L + 1):
        f = 1 - abs(k) / (L + 1)
        rgb[c, c + k] = np.maximum(rgb[c, c + k], np.array(col) * f)
        rgb[c + k, c] = np.maximum(rgb[c + k, c], np.array(col) * f)
    rgb[c, c] = (255, 255, 255)
    return _surf_rgb(rgb)


# ----------------------------------------------------------------------------
# дым, пыль, пар
# ----------------------------------------------------------------------------
def puff_frames(R, n=8, tone="dark", seed=3, fire_start=False):
    """Клуб дыма. tone: dark | grey | light | dust | steam."""
    pal = {"dark": P.SMOKE_DARK, "grey": P.SMOKE_LIGHT[2:] + P.SMOKE_DARK[2:3], "light": P.SMOKE_LIGHT,
           "dust": P.DIRT, "steam": P.WATER_FOAM}[tone]
    rng = np.random.default_rng(seed)
    S = int(R * 2.4) + 3
    c = S / 2
    X, Y, th = _grid(S)
    lobes = [(c + rng.uniform(-0.4, 0.4) * R, c + rng.uniform(-0.4, 0.4) * R, rng.uniform(0.5, 0.75) * R)
             for _ in range(4)]
    frames = []
    for i in range(n):
        t = i / max(1, n - 1)
        g = 0.55 + 0.45 * t
        field = np.full((S, S), -4.0, np.float32)
        for lx, ly, lr in lobes:
            dd = np.hypot(X + 0.5 - (c + (lx - c) * g), Y + 0.5 - (c + (ly - c) * g)) / (lr * g)
            field = np.maximum(field, 1 - dd)
        nz = _fbm(X / max(2.0, R * 0.4) + t, Y / max(2.0, R * 0.4), seed + 4, 2)
        field += (nz - 0.5) * 0.35
        mask = field > 0
        lx = ((X + 0.5 - c) + (Y + 0.5 - c)) / (R * 2.4)
        v = 0.4 + lx * 1.1 - field * 0.5 + (nz - 0.5) * 0.4
        rgb = _ramp(pal, v, th)
        if fire_start and t < 0.35:
            hot = mask & (field > 0.35 + t)
            rgb[hot] = _ramp(P.FIRE[2:6], 1 - field * 1.2 + t * 2, th)[hot]
        dens = 1 - t
        alpha = np.zeros((S, S), np.uint8)
        keep = mask & ((field * 0.9 + dens * 0.7 - 0.45) > th * 0.55)
        alpha[keep] = int(235 * (0.55 + 0.45 * dens))
        frames.append(_surf_rgba(rgb, alpha))
    return frames


def splash_frames(R=9, n=9, seed=5):
    """Всплеск при падении в воду: белый столб, разлетающееся кольцо пены."""
    S = int(R * 2.6) + 3
    c = S / 2
    X, Y, th = _grid(S)
    d = np.hypot(X + 0.5 - c, Y + 0.5 - c)
    nz = _fbm(X / 2.5, Y / 2.5, seed, 2)
    frames = []
    for i in range(n):
        t = i / max(1, n - 1)
        col_r = R * 0.55 * (1 - t) ** 0.7  # столб
        ring_r = R * (0.3 + 0.95 * t)
        ring = np.clip(1 - np.abs(d - ring_r) / (1.2 + R * 0.18 * (1 - t)), 0, 1) * (1 - t * 0.85)
        core = np.clip(1 - d / max(0.5, col_r), 0, 1)
        f = np.maximum(core * 1.2, ring) + (nz - 0.5) * 0.5
        mask = f > 0.15 + th * 0.35 * t
        v = 1 - np.clip(f, 0, 1) + ((X - c) + (Y - c)) / (R * 6)
        rgb = _ramp(P.WATER_FOAM, v, th)
        alpha = np.where(mask, 235, 0).astype(np.uint8)
        frames.append(_surf_rgba(rgb, alpha))
    return frames


def wake_frames(n=6):
    """След пены за кораблём: расплывающееся пятно."""
    out = []
    for i in range(n):
        t = i / (n - 1)
        r = 2 + 4 * t
        S = 14
        c = S / 2
        X, Y, th = _grid(S)
        d = np.hypot(X + 0.5 - c, (Y + 0.5 - c) * 1.3) / r
        v = (1 - d) * (1 - t) * 1.4
        mask = v > th * 0.8
        rgb = _ramp(P.WATER_FOAM, 1 - v, th)
        out.append(_surf_rgba(rgb, np.where(mask, 200, 0).astype(np.uint8)))
    return out


# ----------------------------------------------------------------------------
# снаряды
# ----------------------------------------------------------------------------
def enemy_shot_frames(r=2, n=3, pal=P.ENEMY_SHOT):
    """Вражеская пуля: тёмный контур -> насыщенный ободок -> белое ядро. 3 кадра пульса."""
    frames = []
    S = r * 2 + 5
    c = S / 2
    X, Y, th = _grid(S)
    d = np.hypot(X + 0.5 - c, Y + 0.5 - c)
    for i in range(n):
        k = (0.42, 0.55, 0.48)[i % 3]
        rgb = np.zeros((S, S, 3), np.uint8)
        a = np.zeros((S, S), np.uint8)
        outl = d <= r + 1.3
        rim = d <= r + 0.5
        mid = d <= r * 0.85
        core = d <= max(0.8, r * k)
        rgb[outl] = pal[3]
        rgb[rim] = pal[2]
        rgb[mid] = pal[1]
        rgb[core] = pal[0]
        # блик сверху-слева
        hl = (np.abs(X + 0.5 - (c - r * 0.35)) < 0.6) & (np.abs(Y + 0.5 - (c - r * 0.35)) < 0.6) & mid
        rgb[hl] = (255, 255, 255)
        a[outl] = 255
        frames.append(_surf_rgba(rgb, a))
    return frames


def tracer_sprite(length=7, col=P.TRACER, width=1):
    """Трассер игрока носом вверх: белая головка, тёплый хвост (с альфой)."""
    h = length
    w = width + 2
    rgb = np.zeros((h, w, 3), np.uint8)
    a = np.zeros((h, w), np.uint8)
    cx = w // 2
    for y in range(h):
        t = y / max(1, h - 1)
        ci = min(len(col) - 1, int(t * len(col)))
        rgb[y, cx] = col[ci]
        a[y, cx] = int(255 * (1 - t * 0.55))
        if y <= 1:
            for xx in (cx - 1, cx + 1):
                rgb[y, xx] = col[1]
                a[y, xx] = 150
    return _surf_rgba(rgb, a)


# ----------------------------------------------------------------------------
# декали
# ----------------------------------------------------------------------------
def scorch(R=9, seed=2):
    """Выжженное пятно на земле с тёмным центром и рваным краем."""
    S = int(R * 2) + 3
    c = S / 2
    X, Y, th = _grid(S)
    d = np.hypot(X + 0.5 - c, Y + 0.5 - c) / R
    nz = _fbm(X / 2.6, Y / 2.6, seed, 3)
    f = 1 - d + (nz - 0.5) * 0.7
    mask = f > th * 0.35
    rgb = _ramp([(24, 20, 18), (40, 34, 28), (62, 52, 40)], 1 - f * 1.5, th)
    a = np.where(mask, np.clip(f * 330, 60, 200), 0).astype(np.uint8)
    return _surf_rgba(rgb, a)


def charred(surf):
    """Обугленная копия спрайта (для падающих обломков)."""
    s = surf.copy()
    s.fill((140, 126, 118, 255), special_flags=pygame.BLEND_RGBA_MULT)
    s.fill((16, 10, 6, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return s


# ----------------------------------------------------------------------------
# вода
# ----------------------------------------------------------------------------
def water_glint_frames(T=96, n=8, seed=21):
    """Тайлящиеся кадры бликов на гребнях волн (аддитивно, чёрный = нет).

    Гребни идут в том же направлении, что и статичная зыбь местности, и
    смещаются по фазе — вода «дышит», не создавая шума в игровой зоне.
    """
    Y, X = np.mgrid[0:T, 0:T].astype(np.float32)
    th = BAYER[Y.astype(np.int32) % 4, X.astype(np.int32) % 4]
    tau = math.tau
    # периодическая «рябь» для разбиения гребней на штрихи
    brk = (np.sin(tau * (3 * X + 1 * Y) / T + 1.3) + np.sin(tau * (-2 * X + 5 * Y) / T + 0.4)
           + np.sin(tau * (7 * X - 3 * Y) / T + 2.2) * 0.5)
    frames = []
    for i in range(n):
        ph = tau * i / n
        a = np.sin(tau * (2 * X + 4 * Y) / T + ph + brk * 0.55)
        b = np.sin(tau * (5 * X + 3 * Y) / T - ph * 2 + brk * 0.4)
        crest = (a > 0.955) & (brk > 0.75)
        spark = (b > 0.99) & (brk > 1.2)
        v = np.zeros((T, T), np.float32)
        v[crest] = 0.45 + (a[crest] - 0.955) * 6
        v[spark] = 1.0
        v = np.where(v > th * 0.4, v, 0)
        rgb = np.stack([v * 46, v * 62, v * 72], axis=-1)
        frames.append(_surf_rgb(np.clip(rgb, 0, 255)))
    return frames


# ----------------------------------------------------------------------------
# облака
# ----------------------------------------------------------------------------
CLOUD_TONES = [(255, 255, 255), (242, 246, 252), (220, 228, 240), (190, 200, 220), (156, 166, 192)]


def cloud(w=90, h=54, seed=0, tones=CLOUD_TONES):
    """Кучевое облако: объединение «пухлых» эллипсов + шум; освещение по
    градиенту плотности (свет сверху-слева), рваные полупрозрачные края."""
    rng = np.random.default_rng(seed + 100)
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    th = BAYER[Y.astype(np.int32) % 4, X.astype(np.int32) % 4]
    D = np.full((h, w), -3.0, np.float32)
    n = 5 + int(w / 32)
    for i in range(n):
        u = rng.uniform(0.25, 0.75)
        cx = w * u
        cy = h * rng.uniform(0.36, 0.64) - (0.5 - abs(u - 0.5)) * h * 0.3
        rx = w * rng.uniform(0.1, 0.2)
        ry = min(rx * rng.uniform(0.7, 0.95), h * 0.3)
        D = np.maximum(D, 1 - np.hypot((X - cx) / rx, (Y - cy) / ry))
    nz = _fbm(X / 9.0, Y / 9.0, seed, 3)
    D = D + (nz - 0.5) * 0.55
    # затухание к краям спрайта: силуэт никогда не упирается в рамку
    ex = np.abs(X + 0.5 - w / 2) / (w / 2)
    ey = np.abs(Y + 0.5 - h / 2) / (h / 2)
    D = D - np.clip(np.hypot(ex, ey * 0.9) - 0.5, 0, 2) * 2.6
    # свет: разность плотности в направлении источника
    Ds = np.full_like(D, -3.0)
    Ds[3:, 3:] = D[:-3, :-3]
    light = D - Ds  # >0 — грань, обращённая к свету
    v = 0.55 - light * 1.4 - np.clip(D, 0, 1) * 0.15 + (nz - 0.5) * 0.3
    rgb = _ramp(tones, v, th, 0.8)
    alpha = np.zeros((h, w), np.uint8)
    edge = (D > 0.0) & (D <= 0.09)
    mid = (D > 0.09) & (D <= 0.2)
    core = D > 0.2
    alpha[edge & (th < 0.5)] = 110
    alpha[mid] = 190
    alpha[core] = 238
    return _surf_rgba(rgb, alpha)


def cloud_shadow(c, k=52):
    s = c.copy()
    s.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
    s.fill((255, 255, 255, k), special_flags=pygame.BLEND_RGBA_MULT)
    return s
