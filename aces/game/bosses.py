"""Боссы: составные цели с уничтожаемыми огневыми точками и фазами."""
import math
import random
from functools import lru_cache
import pygame

from .. import assets, audio, data
from ..config import FIELD_W, H
from ..gfx.ground import Canvas, OUT
from ..util import shade, hash2, vnoise
from . import fire as F
from .entities import Effect


# ---------------- спрайты наземных боссов ----------------

@lru_cache(maxsize=None)
def _armored_car(turret=True, loco=False):
    cv = Canvas(26, 46)
    base = (78, 82, 74)
    for y in range(2, 44):
        for x in range(2, 24):
            f = 1.15 - (x - 2) / 22 * 0.4
            if y % 7 == 0:
                f *= 0.85
            c = base
            if vnoise(x * 0.25, y * 0.25, 4) > 0.64:
                c = (98, 92, 64)
            cv.set(x, y, shade(c, f))
    for y in range(4, 42, 5):
        cv.set(3, y, (40, 40, 40))
        cv.set(22, y, (40, 40, 40))
    if loco:
        cv.disc(13, 8, 3, (40, 40, 40))
        cv.rect(7, 30, 12, 10, (60, 62, 58))
        cv.rect(9, 32, 8, 2, (180, 140, 60))
    cv.outline()
    return cv.surface()


@lru_cache(maxsize=None)
def _maus():
    cv = Canvas(48, 72)
    base = (164, 146, 92)
    camo = (82, 96, 60)
    for x0 in (1, 39):
        for y in range(2, 70):
            for x in range(x0, x0 + 8):
                c = (50, 48, 42) if (y % 3) else (82, 78, 68)
                cv.set(x, y, c)
    for y in range(4, 68):
        for x in range(8, 40):
            c = camo if vnoise(x * 0.2, y * 0.2, 9) > 0.6 else base
            f = 1.15 - (x - 8) / 32 * 0.35 - (0.15 if y > 56 else 0)
            cv.set(x, y, shade(c, f))
    for y in range(56, 66, 2):
        cv.rect(12, y, 24, 1, shade(base, 0.6))
    cv.outline()
    return cv.surface()


@lru_cache(maxsize=None)
def _maus_turret():
    S = 49
    c = S // 2
    cv = Canvas(S, S)
    for y in range(1, c - 4):
        cv.rect(c - 1, y, 3, 1, (56, 58, 56))
    cv.rect(c - 2, 1, 5, 3, (60, 62, 60))
    for y in range(c - 9, c + 11):
        for x in range(c - 10, c + 11):
            if abs(x - c) + max(0, y - c - 4) > 12:
                continue
            f = 1.15 - (x - c + 10) / 21 * 0.4
            cv.set(x, y, shade((164, 146, 92), f))
    cv.rect(c - 6, c + 4, 4, 3, (110, 100, 70))
    cv.outline()
    return cv.surface()


@lru_cache(maxsize=None)
def _flaktower():
    cv = Canvas(132, 132)
    conc = (150, 148, 140)
    for y in range(2, 130):
        for x in range(2, 130):
            f = 1.0 + (hash2(x, y, 3) - 0.5) * 0.08
            if x < 8 or y < 8:
                f += 0.15
            if x > 123 or y > 123:
                f -= 0.25
            c = conc
            if vnoise(x * 0.06, y * 0.06, 2) > 0.62:
                c = (120, 118, 112)
            cv.set(x, y, shade(c, f))
    for (x0, y0) in ((4, 4), (96, 4), (4, 96), (96, 96)):
        for y in range(y0, y0 + 32):
            for x in range(x0, x0 + 32):
                d = math.hypot(x - x0 - 16, y - y0 - 16)
                if d < 15:
                    cv.set(x, y, shade((110, 108, 100), 1.1 - d / 40))
                elif d < 16:
                    cv.set(x, y, (60, 60, 58))
    for k in range(10, 122, 14):
        cv.rect(40, k, 52, 1, (120, 118, 110))
    cv.outline()
    return cv.surface()


# ---------------- части босса ----------------

class Part:
    def __init__(self, boss, ox, oy, hp, pattern, cd, r=10, turret=None, name="", rot=True, phase=0):
        self.boss = boss
        self.ox, self.oy = ox, oy
        self.hp = self.max_hp = hp
        self.pattern = pattern
        self.cd_base = cd
        self.cd = random.uniform(0.8, cd + 0.8)
        self.r = r
        self.turret = turret
        self.angle = 180.0
        self.dead = False
        self.flash = 0.0
        self.rot = rot
        self.phase = phase
        self.smoke_t = 0.0

    @property
    def x(self):
        return self.boss.x + self.ox

    @property
    def y(self):
        return self.boss.y + self.oy


class Boss:
    is_air = True
    heavy = True

    def __init__(self, world, bid):
        self.world = world
        self.bid = bid
        self.name = data.BOSS_NAMES[bid]
        self.x = FIELD_W / 2
        self.y = -140
        self.t = 0.0
        self.dead = False
        self.escaped = False
        self.dying = 0.0
        self.flash = 0.0
        self.parts = []
        self.core_r = []  # (ox, oy, r)
        self.core_patterns = []  # (phase_threshold, pattern, cd, ox, oy)
        self.core_cd = {}
        self.ground = False
        self.armored = False
        self.burn = 0.0
        self.burn_dps = 0.0
        self.group = None
        self.fast = False
        self.enter_y = 92
        self.body = None
        self.rails = False
        mult = world.diff["hp"] * world.hp_scale * 1.2
        getattr(self, "_build_" + bid)(mult)
        self.max_hp = self.hp
        self.is_air = not self.ground

    # ---------------- конструкторы ----------------
    def _air_body(self, key):
        self.sprite = assets.boss_plane(key)
        self.body = self.sprite.get(0, 0)

    def _build_bv238(self, m):
        self._air_body("bv238")
        self.hp = 1100 * m
        self.core_r = [(0, 0, 18), (-40, 8, 14), (40, 8, 14), (0, -35, 10)]
        for ox, oy in ((-27, 12), (27, 12)):
            self.parts.append(Part(self, ox, oy, 160 * m, "spread3", 1.6, 9, name="Стрелок"))
        self.parts.append(Part(self, 0, 44, 220 * m, "b_aimed5", 2.2, 9, name="Носовая турель"))
        self.parts.append(Part(self, 0, -18, 200 * m, "ring8", 2.6, 9, name="Верхняя турель"))
        self.core_patterns = [(0.66, "b_ring16", 3.6, 0, 20), (0.33, "b_spiral", 0.16, 0, 0)]

    def _build_me323(self, m):
        self._air_body("me323")
        self.hp = 1400 * m
        self.core_r = [(0, 0, 18), (-36, 6, 14), (36, 6, 14)]
        for ox in (-26, -14, 14, 26):
            self.parts.append(Part(self, ox, 10, 140 * m, "aimed1", 1.2, 8, name="Мотор"))
        self.parts.append(Part(self, 0, 30, 260 * m, "b_wall", 2.6, 10, name="Грузовой люк"))
        self.parts.append(Part(self, 16, -4, 180 * m, "burst", 1.8, 8, name="Блистер"))
        self.core_patterns = [(0.6, "b_shells", 2.4, 0, 30), (0.3, "b_cross", 0.5, 0, 0)]

    def _build_ju390(self, m):
        self._air_body("ju390")
        self.hp = 1700 * m
        self.core_r = [(0, 0, 18), (-38, 6, 14), (38, 6, 14)]
        for ox in (-38, 38):
            self.parts.append(Part(self, ox, 4, 200 * m, "spread5", 2.0, 9, name="Мотор"))
        self.parts.append(Part(self, 0, 40, 260 * m, "b_stream", 2.2, 9, name="Носовая турель"))
        self.parts.append(Part(self, 0, -2, 240 * m, "ring", 3.0, 9, name="Верхняя турель"))
        self.parts.append(Part(self, 0, -26, 220 * m, "b_aimed5", 2.4, 9, name="Хвостовой стрелок"))
        self.core_patterns = [(0.66, "b_spiral", 0.14, 0, 0), (0.33, "b_ring16", 2.2, 0, 10)]

    def _build_horten(self, m):
        self._air_body("horten")
        self.hp = 2600 * m
        self.fast = True
        self.core_r = [(0, 0, 22), (-30, -10, 16), (30, -10, 16), (-55, -26, 12), (55, -26, 12)]
        for ox in (-16, 16):
            self.parts.append(Part(self, ox, 6, 300 * m, "needles", 1.0, 9, name="Пушка MK 108"))
        for ox in (-44, 44):
            self.parts.append(Part(self, ox, -16, 260 * m, "spread5", 2.0, 9, name="Подвесная турель"))
        self.core_patterns = [(0.75, "b_cross", 0.45, 0, 10), (0.5, "b_stream", 1.4, 0, 30),
                              (0.25, "b_spiral", 0.09, 0, 0)]

    def _build_train(self, m):
        self.ground = True
        self.armored = True
        self.rails = True
        self.hp = 1300 * m
        car = _armored_car()
        loco = _armored_car(loco=True)
        self.cars = [(-92, car), (-46, car), (0, loco), (46, car), (92, car)]
        self.body = None
        self.core_r = [(0, 0, 14)]
        self.enter_y = 160
        tur = assets.g("ship_turret", 1)
        flak = assets.g("flak_gun", "grey")
        self.parts.append(Part(self, 0, -92, 200 * m, "flak", 1.4, 10, turret=flak, name="Зенитка"))
        self.parts.append(Part(self, 0, -46, 280 * m, "shell3", 2.0, 10, turret=tur, name="Орудие"))
        self.parts.append(Part(self, 0, 46, 280 * m, "shell3", 2.0, 10, turret=tur, name="Орудие"))
        self.parts.append(Part(self, 0, 92, 200 * m, "flak", 1.4, 10, turret=flak, name="Зенитка"))
        self.core_patterns = [(0.6, "b_wall", 2.6, 0, 10), (0.3, "b_ring16", 2.0, 0, 0)]

    def _build_maus(self, m):
        self.ground = True
        self.armored = True
        self.hp = 1900 * m
        self.body = _maus()
        self.core_r = [(0, 0, 22), (0, 22, 16)]
        self.enter_y = 110
        self.parts.append(Part(self, 0, -6, 420 * m, "b_shells", 2.4, 13, turret=_maus_turret(), name="Башня"))
        flak = assets.g("flak_gun", "green")
        for ox in (-14, 14):
            self.parts.append(Part(self, ox, 26, 180 * m, "flak", 1.5, 8, turret=flak, name="Пулемёт"))
        self.core_patterns = [(0.66, "b_wall", 3.0, 0, 30), (0.33, "b_cross", 0.6, 0, 0)]

    def _build_battleship(self, m):
        self.ground = True
        self.armored = True
        self.hp = 2600 * m
        self.body = assets.g("ship", "battleship")
        self.core_r = [(0, -40, 18), (0, 0, 18), (0, 40, 18), (0, 76, 14), (0, -76, 14)]
        self.enter_y = 150
        big = assets.g("ship_turret", 2)
        small = assets.g("ship_turret", 1)
        for oy in (-70, -44, 52, 74):
            self.parts.append(Part(self, 0, oy, 380 * m, "b_shells" if oy < 0 else "spread5", 2.6, 14,
                                   turret=big, name="Главный калибр"))
        for ox, oy in ((-15, -12), (15, -12), (-15, 22), (15, 22)):
            self.parts.append(Part(self, ox, oy, 160 * m, "flak", 1.3, 8, turret=small, name="ПВО"))
        self.core_patterns = [(0.5, "b_ring16", 2.6, 0, 0), (0.25, "b_spiral", 0.12, 0, 0)]

    def _build_flaktower(self, m):
        self.ground = True
        self.armored = True
        self.hp = 2400 * m
        self.body = _flaktower()
        self.core_r = [(0, 0, 40), (-30, -30, 20), (30, 30, 20), (30, -30, 20), (-30, 30, 20)]
        self.enter_y = 120
        big = assets.g("ship_turret", 2)
        for ox, oy in ((-46, -46), (46, -46), (-46, 46), (46, 46)):
            self.parts.append(Part(self, ox, oy, 340 * m, "flak" if oy < 0 else "b_aimed5", 1.6, 14,
                                   turret=big, name="Башня 12.8 см"))
        self.core_patterns = [(0.8, "b_ring16", 3.0, 0, 0), (0.5, "b_spiral", 0.14, 0, 0),
                              (0.25, "b_cross", 0.4, 0, 0)]

    # ---------------- логика ----------------
    @property
    def r(self):
        return 40

    def frac(self):
        return max(0.0, self.hp / self.max_hp)

    def update(self, dt):
        w = self.world
        self.t += dt
        t = self.t
        if self.dying > 0:
            self.dying -= dt
            if random.random() < 0.35:
                ox = random.uniform(-50, 50)
                oy = random.uniform(-50, 50)
                w.explode(self.x + ox, self.y + oy, random.choice(("small", "mid")), sound=random.random() < 0.3,
                          ground=self.ground)
            if self.dying <= 0:
                self.dead = True
                w.explode(self.x, self.y, "huge", sound=True, ground=self.ground)
                if not self.ground and self.body is not None:
                    from . import vfx
                    a, b, side = vfx.split_sprite(self.body)
                    w.fx_air.append(vfx.FallingWreck(w, b, self.x, self.y, 0, 20, 2.4, heavy=True, spin=50))
                    w.fx_air.append(vfx.FallingWreck(w, a, self.x + side * 30, self.y, side * 40, 10, 2.0,
                                                     heavy=True, spin=side * 140))
                for k in range(5):
                    w.explode(self.x + random.uniform(-40, 40), self.y + random.uniform(-40, 40), "mid",
                              ground=self.ground)
                w.on_boss_dead(self)
            self.y += 12 * dt if not self.ground else 0
            return
        # движение
        if self.y < self.enter_y:
            self.y = min(self.enter_y, self.y + 40 * dt)
        else:
            if self.bid == "horten":
                ph = 1 - self.frac()
                self.x = FIELD_W / 2 + math.sin(t * (0.7 + ph)) * 70
                self.y = self.enter_y + math.sin(t * 1.3) * 20
            elif self.rails:
                self.y = self.enter_y + math.sin(t * 0.35) * 40
            elif self.ground:
                self.x = FIELD_W / 2 + math.sin(t * 0.3) * 30
                self.y = self.enter_y + math.sin(t * 0.21) * 10
            else:
                self.x = FIELD_W / 2 + math.sin(t * 0.45) * 60
                self.y = self.enter_y + math.sin(t * 0.8) * 10
        active = self.y >= self.enter_y - 2
        frac = self.frac()
        for p in self.parts:
            if p.dead:
                p.smoke_t -= dt
                if p.smoke_t <= 0:
                    p.smoke_t = 0.12
                    w.fx_air.append(Effect(assets.smoke, p.x + random.uniform(-3, 3), p.y, fps=8, vy=-10))
                continue
            if p.flash > 0:
                p.flash -= dt
            if p.turret is not None:
                target = math.degrees(math.atan2(-(w.player.x - p.x), -(w.player.y - p.y)))
                da = (target - p.angle + 180) % 360 - 180
                p.angle += max(-90 * dt, min(90 * dt, da))
            if active:
                p.cd -= dt * (1.4 if frac < 0.33 else 1.0)
                if p.cd <= 0:
                    p.cd = p.cd_base / w.diff["fire"]
                    F.fire(w, p.x, p.y, p.pattern)
                    audio.play("enemy_shot", 0.5)
        if active:
            for i, (thr, pat, cd, ox, oy) in enumerate(self.core_patterns):
                if frac <= thr:
                    c = self.core_cd.get(i, 1.0) - dt
                    if c <= 0:
                        c = cd / w.diff["fire"]
                        F.fire(w, self.x + ox, self.y + oy, pat)
                    self.core_cd[i] = c
        if self.flash > 0:
            self.flash -= dt
        if self.burn > 0:
            self.burn -= dt
            self.damage(self.burn_dps * dt, silent=True)
        if frac < 0.5 and random.random() < 0.2:
            ox, oy, _ = random.choice(self.core_r)
            w.fx_air.append(Effect(assets.smoke, self.x + ox, self.y + oy, fps=7, vy=-20))

    def hit_test(self, x, y, r):
        """Возвращает часть (Part), self или None."""
        if self.dying > 0:
            return None
        for p in self.parts:
            if not p.dead and (p.x - x) ** 2 + (p.y - y) ** 2 < (p.r + r) ** 2:
                return p
        for ox, oy, cr in self.core_r:
            if (self.x + ox - x) ** 2 + (self.y + oy - y) ** 2 < (cr + r) ** 2:
                return self
        return None

    def damage_part(self, part, v):
        part.hp -= v
        part.flash = 0.05
        self.damage(v * 0.35)
        if part.hp <= 0 and not part.dead:
            part.dead = True
            self.world.explode(part.x, part.y, "mid", sound=True)
            self.world.on_part_destroyed(self, part)

    def damage(self, v, silent=False):
        if self.dying > 0 or self.dead:
            return False
        self.hp -= v
        if not silent:
            self.flash = 0.04
        if self.hp <= 0:
            self.hp = 0
            self.dying = 2.6
            self.world.clear_bullets()
            audio.play("big_boom")
        return False

    def draw_shadow(self, s, off):
        if self.ground or self.body is None:
            return
        sh = self.sprite.shadow
        s.blit(sh, (int(self.x - sh.get_width() / 2 + off[0] * 1.6), int(self.y - sh.get_height() / 2 + off[1] * 1.6)))

    def draw(self, s):
        x, y = int(self.x), int(self.y)
        if self.rails:
            for rx in (-6, 6):
                s.fill((60, 56, 50), (x + rx - 1, 0, 3, H))
                s.fill((150, 150, 156), (x + rx, 0, 1, H))
            for ry in range(0, H, 5):
                s.fill((84, 66, 48), (x - 9, ry, 18, 2))
            for oy, img in self.cars:
                im = assets.tint_of(img) if self.flash > 0 and int(self.world.t * 30) % 3 == 0 else img
                s.blit(im, (x - im.get_width() // 2, y + oy - im.get_height() // 2))
        elif self.body is not None:
            img = self.body if self.ground else self.sprite.get(0, int(self.t * 30))
            if self.flash > 0 and int(self.world.t * 30) % 3 == 0:
                img = assets.tint_of(img)
            s.blit(img, (x - img.get_width() // 2, y - img.get_height() // 2))
        for p in self.parts:
            if p.turret is not None:
                tur = p.turret
                if p.dead:
                    tur = assets.wreck_of(tur)
                elif p.flash > 0:
                    tur = assets.tint_of(tur)
                img = assets.rotated(tur, p.angle, 8)
                s.blit(img, (int(p.x - img.get_width() / 2), int(p.y - img.get_height() / 2)))
            elif not p.dead:
                if p.flash > 0 or (self.world.t * 3 % 1 < 0.15):
                    pygame.draw.circle(s, (255, 220, 120), (int(p.x), int(p.y)), 3)
                    pygame.draw.circle(s, (255, 255, 230), (int(p.x), int(p.y)), 1)
            else:
                pygame.draw.circle(s, (40, 30, 26), (int(p.x), int(p.y)), 4)
                if int(self.world.t * 12) % 2:
                    s.fill((255, 150, 40), (int(p.x) - 1, int(p.y) - 1, 2, 2))
