"""Самолёт игрока: управление с инерцией, форсаж, «бочка», вооружение, ведомые."""
import math
import random
import pygame

from .. import assets, audio
from ..config import FIELD_W, FIELD_X, H
from .entities import Bullet, Bomb, Effect, Debris

UP = -math.pi / 2


class Player:
    def __init__(self, world, lo):
        self.world = world
        self.lo = lo
        self.sprite = assets.plane(lo.id, lo.skin)
        self.x = FIELD_W / 2
        self.y = H + 40
        self.vx = self.vy = 0.0
        self.hp = lo.max_hp
        self.alive = True
        self.power = min(lo.power_start, lo.power_max)
        self.fire_cd = 0.0
        self.alt = 0
        self.special_cd = 1.0
        self.heavy_cd = 1.5
        self.tail_cd = 0.4
        self.strikes = lo.strikes
        self.invuln = 2.0
        self.bank = 0.0
        self.t = 0.0
        self.wep = lo.wep_cap
        self.wep_on = False
        self.no_hit_t = 0.0
        self.ext_used = False
        self.chance_used = False
        self.intro = True
        self.dmg_taken_total = 0.0
        self.muzzle = 0.0
        self.roll_t = 0.0
        self.roll_cd = 0.0
        self.roll_dir = 0
        self.shield = lo.shield
        self.shield_t = 0.0

    @property
    def hitr(self):
        return self.lo.hitbox

    @property
    def rolling(self):
        return self.roll_t > 0

    def update(self, dt, inp, autofire):
        w = self.world
        lo = self.lo
        self.t += dt
        if not self.alive:
            return
        if self.intro:
            self.y -= 120 * dt
            if self.y <= H - 70:
                self.intro = False
            return
        dx, dy = inp.axis()
        mag = math.hypot(dx, dy)
        if mag > 1:
            dx, dy = dx / mag, dy / mag
        if inp.mouse_held and inp.mouse is not None:
            mx, my = inp.mouse[0] - FIELD_X, inp.mouse[1] - 18
            ddx, ddy = mx - self.x, my - self.y
            d = math.hypot(ddx, ddy)
            if d > 2:
                k = min(1.0, d / 30)
                dx, dy = ddx / d * k, ddy / d * k
        spd = lo.speed
        # Форсаж
        self.wep_on = False
        if inp.held("wep") and self.wep > 0.02 and (dx or dy):
            spd *= lo.wep_speed
            self.wep = max(0.0, self.wep - dt)
            self.wep_on = True
            if lo.wep_repair:
                self.hp = min(lo.max_hp, self.hp + lo.max_hp * 0.03 * dt)
            if random.random() < 0.5:
                w.fx_air.append(Effect(assets.smoke_light, self.x, self.y + 12, fps=16, vy=60))
        else:
            self.wep = min(lo.wep_cap, self.wep + lo.wep_cap * lo.wep_regen * dt)
        # «Бочка» — рывок с неуязвимостью
        self.roll_cd = max(0.0, self.roll_cd - dt)
        if inp.pressed("roll") and self.roll_cd <= 0 and not self.rolling:
            self.roll_t = 0.45
            self.roll_cd = lo.roll_cd
            self.roll_dir = (1 if dx > 0 else -1) if abs(dx) > 0.1 else (1 if self.bank >= 0 else -1)
            audio.play("strike", 0.4)
        if self.rolling:
            self.roll_t -= dt
            dx = self.roll_dir * 1.0
            spd *= 1.7
        # Инерция
        tvx, tvy = dx * spd, dy * spd
        acc = lo.accel * (3 if self.rolling else 1)
        for attr, tv in (("vx", tvx), ("vy", tvy)):
            v = getattr(self, attr)
            dv = tv - v
            step = acc * dt
            v = tv if abs(dv) <= step else v + math.copysign(step, dv)
            setattr(self, attr, v)
        drift = w.weather.player_drift() if w.weather else 0.0
        self.x += (self.vx + drift) * dt
        self.y += self.vy * dt
        self.x = max(10, min(FIELD_W - 10, self.x))
        self.y = max(16, min(H - 14, self.y))
        target_bank = -1 if self.vx < -20 else (1 if self.vx > 20 else 0)
        self.bank += (target_bank - self.bank) * min(1, dt * 10)
        # Оружие
        firing = autofire or inp.held("fire") or inp.mouse_held
        self.fire_cd -= dt
        if firing and self.fire_cd <= 0 and not self.rolling:
            self.fire_cd = 1.0 / lo.rof
            self.shoot()
        self.special_cd -= dt
        if self.special_cd <= 0 and (firing or lo.special == "bombs"):
            self.fire_special()
        if lo.heavy:
            self.heavy_cd -= dt
            if self.heavy_cd <= 0:
                self.fire_heavy()
        if inp.pressed("strike"):
            w.air_strike()
        # Защита и ремонт
        if self.invuln > 0:
            self.invuln -= dt
        self.no_hit_t += dt
        if lo.regen and self.no_hit_t > 3 and self.hp < lo.max_hp:
            self.hp = min(lo.max_hp, self.hp + lo.max_hp * lo.regen * dt)
        if lo.shield and self.shield < lo.shield:
            self.shield_t -= dt
            if self.shield_t <= 0:
                self.shield = lo.shield
                w.popup("ЩИТ ГОТОВ", self.x, self.y - 20, (140, 200, 255))
        if self.muzzle > 0:
            self.muzzle -= dt
        if self.hp < lo.max_hp * 0.35 and random.random() < 0.3:
            w.fx_air.append(Effect(assets.smoke, self.x + random.uniform(-3, 3), self.y + 4, fps=10, vy=50))

    # --------------------------------------------------------------
    def _bullet(self, x, y, ang, kind, dmg, spd=420):
        lo = self.lo
        b = Bullet(x, y, ang, spd * lo.bullet_speed, dmg, kind)
        if random.random() < lo.crit:
            b.crit = True
            b.dmg *= lo.crit_mult
        if lo.explosive and random.random() < lo.explosive:
            b.explosive = True
        if (lo.pierce and kind == "cannon") or (lo.pierce_chance and random.random() < lo.pierce_chance):
            b.pierce = max(b.pierce, 1)
        b.homing = lo.homing
        self.world.pbullets.append(b)
        return b

    def shoot(self):
        lo = self.lo
        n = min(9, lo.streams + self.power)
        dmg = lo.dmg * (1 + 0.12 * self.power)
        x, y = self.x, self.y - 10
        g = lo.gun
        self.alt ^= 1
        self.muzzle = 0.04
        if g in ("mg", "mixed"):
            mg_n = n if g == "mg" else max(1, n - 1)
            if g == "mixed" and self.alt:
                self._bullet(x, y - 2, UP, "cannon", dmg * 2.0, 380)
            spread = max(0, mg_n - 3) * 0.045
            for i in range(mg_n):
                k = (i - (mg_n - 1) / 2)
                off = k * (5 if g == "mg" else 4)
                if g == "mixed" and abs(off) < 3:
                    off = 3 * (1 if k >= 0 else -1)
                a = UP + (k / max(1, (mg_n - 1) / 2)) * spread if mg_n > 1 else UP
                if i % 2 == self.alt or mg_n <= 2:
                    self._bullet(x + off, y + abs(k) * 2, a, "mg", dmg * (0.85 if g == "mixed" else 1))
            audio.play("shot", 0.6)
        elif g in ("cannon", "jet"):
            cn = 1 + n // 2
            spread = max(0, cn - 2) * 0.05
            for i in range(cn):
                k = (i - (cn - 1) / 2)
                a = UP + (k / max(1, (cn - 1) / 2)) * spread if cn > 1 else UP
                if i % 2 == self.alt or cn == 1:
                    self._bullet(x + k * 6, y + abs(k) * 2, a, "cannon", dmg * 2.0, 400 if g == "cannon" else 470)
            audio.play("cannon", 0.5)
        elif g == "focus":
            for i in range(n):
                k = (i - (n - 1) / 2)
                if i % 2 == self.alt or n <= 2:
                    self._bullet(x + k * 2.2, y - 2, UP + k * 0.006, "mg2" if i % 2 else "mg", dmg * 1.3)
            audio.play("shot", 0.6)
        if lo.lv["pattern"] >= 5 and self.alt:
            for sgn in (-1, 1):
                self._bullet(x + sgn * 8, y + 6, UP + sgn * 0.55, "mg", dmg * 0.8)

    def fire_special(self):
        lo = self.lo
        lv = lo.special_lv
        power = 1 + 0.25 * (lv >= 1) + 0.25 * (lv >= 4)
        count = 1 + (lv >= 2) + (lv >= 4) + (lv >= 5)
        rate = 1.5 if lv >= 3 else 1.0
        sp = lo.special
        if sp == "cannon":
            self.special_cd = 1.1 / rate
            for i in range(count):
                k = i - (count - 1) / 2
                b = self._bullet(self.x + k * 6, self.y - 14, UP + k * 0.08, "cannon", lo.dmg * 4.0 * power, 360)
                b.pierce = 2
            audio.play("cannon", 0.7)
        elif sp == "rockets":
            self.special_cd = 1.7 / rate
            self.launch_rockets(1 + count, lo.dmg * 3.6 * power)
        elif sp == "bombs":
            self.special_cd = 1.5 / rate
            for i in range(count):
                k = i - (count - 1) / 2
                self.world.bombs.append(Bomb(self.x + k * 10, self.y - 4, lo.dmg * 7 * power * lo.bomb_mult,
                                             radius=22 + lv * 2))

    def fire_heavy(self):
        lo = self.lo
        w = self.world
        pw = lo.heavy_pow
        h = lo.heavy
        if h == "rockets":
            self.heavy_cd = 2.6
            self.launch_rockets(2, lo.dmg * 3.5 * pw)
        elif h == "hvar":
            self.heavy_cd = 2.4
            self.launch_rockets(2, lo.dmg * 7.0 * pw, turn=7.0)
        elif h == "tailgun":
            self.heavy_cd = 0.32 / pw
            self.tail_gunner()
        elif h == "bombs":
            self.heavy_cd = 2.2
            w.bombs.append(Bomb(self.x, self.y - 4, lo.dmg * 7 * pw * lo.bomb_mult, radius=24))
        elif h == "cannon37":
            self.heavy_cd = 1.6
            b = self._bullet(self.x, self.y - 16, UP, "cannon", lo.dmg * 6.0 * pw, 340)
            b.pierce = 3
            audio.play("cannon", 0.8)
        elif h == "cluster":
            self.heavy_cd = 3.0
            for i in range(8):
                a = i / 8 * math.pi * 2
                bm = Bomb(self.x + math.cos(a) * 14, self.y - 6 + math.sin(a) * 10, lo.dmg * 3.0 * pw * lo.bomb_mult,
                          radius=12)
                bm.dur = 0.45 + i * 0.03
                w.bombs.append(bm)
        elif h == "napalm":
            self.heavy_cd = 3.5
            bm = Bomb(self.x, self.y - 4, 0, radius=0)
            bm.napalm = lo.dmg * 4.0 * pw
            w.bombs.append(bm)

    def launch_rockets(self, n, dmg, turn=4.0):
        w = self.world
        targets = [e for e in w.enemies + w.ground if not e.dead and -10 < e.y < H - 20]
        audio.play("rocket", 0.6)
        for i in range(n):
            side = -1 if i % 2 == 0 else 1
            b = Bullet(self.x + side * (8 + i // 2 * 4), self.y - 4, UP + side * 0.25, 160, dmg, "rocket")
            b.turn = turn
            if targets:
                targets.sort(key=lambda e: (e.x - self.x) ** 2 + (e.y - self.y) ** 2)
                b.target = targets[min(i // 2, len(targets) - 1)]
            w.pbullets.append(b)

    def tail_gunner(self):
        w = self.world
        best = None
        bd = 160 ** 2
        for e in w.enemies:
            if e.dead or e.y < self.y - 30:
                continue
            d = (e.x - self.x) ** 2 + (e.y - self.y) ** 2
            if d < bd:
                bd, best = d, e
        if best:
            a = math.atan2(best.y - self.y, best.x - self.x)
            self._bullet(self.x, self.y + 8, a + random.uniform(-0.05, 0.05), "mg2", self.lo.dmg * 0.7 * self.lo.heavy_pow, 360)

    def hit(self, dmg):
        if self.invuln > 0 or not self.alive or self.intro or self.rolling:
            return False
        w = self.world
        lo = self.lo
        if lo.dodge and random.random() < lo.dodge:
            w.popup("УКЛОН", self.x, self.y - 18, (200, 230, 255))
            self.invuln = 0.25
            return True
        if self.shield > 0:
            self.shield -= 1
            self.shield_t = lo.shield_cd
            self.invuln = 0.6
            w.popup("ЩИТ", self.x, self.y - 18, (140, 200, 255))
            audio.play("hit_metal")
            return True
        dmg *= lo.dmg_taken
        self.hp -= dmg
        self.dmg_taken_total += dmg
        self.invuln = lo.invuln
        self.no_hit_t = 0
        if self.power > 0:
            self.power -= 1
        w.shake(4)
        audio.play("hurt")
        if lo.extinguish and not self.ext_used and 0 < self.hp < lo.max_hp * 0.25:
            self.ext_used = True
            self.hp += lo.max_hp * lo.extinguish
            w.popup("ПОЖАР ПОТУШЕН", self.x, self.y - 20, (120, 200, 255))
        if self.hp <= 0:
            if lo.revive and not self.chance_used:
                self.chance_used = True
                self.hp = lo.max_hp * lo.revive
                self.invuln = 3.0
                w.explode(self.x, self.y, "mid")
                w.clear_bullets()
                w.popup("ВТОРОЙ ШАНС!", self.x, self.y - 24, (255, 230, 120), big=True)
                return True
            self.hp = 0
            self.alive = False
            w.player_dead()
        return True

    def draw_shadow(self, s, off):
        if not self.alive:
            return
        sh = self.sprite.shadow
        s.blit(sh, (int(self.x - sh.get_width() / 2 + off[0]), int(self.y - sh.get_height() / 2 + off[1])))

    def draw(self, s):
        if not self.alive:
            return
        if self.invuln > 0 and not self.intro and not self.rolling and int(self.t * 20) % 2:
            return
        if self.rolling:
            ph = (0.45 - self.roll_t) / 0.45
            frames = (-1, 0, 1, 0)
            b = frames[int(ph * 8) % 4] * self.roll_dir
            img = self.sprite.get(b, int(self.t * 30))
            k = abs(math.cos(ph * math.pi * 2))
            img = pygame.transform.scale(img, (max(4, int(img.get_width() * (0.35 + 0.65 * k))), img.get_height()))
        else:
            b = int(round(self.bank))
            img = self.sprite.get(b, int(self.t * 30))
        s.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))
        if self.muzzle > 0:
            lv = assets.vfx["muzzle"]
            m = lv[0] if int(self.t * 40) % 2 else lv[1]
            mw, mh = m.get_size()
            for gx, gy in self.sprite.guns[:4]:
                s.blit(m, (int(self.x + gx - mw / 2), int(self.y + gy - mh / 2 - 3)), special_flags=pygame.BLEND_ADD)
        if self.wep_on:
            for gx, gy in self.sprite.engines:
                s.fill((255, 200, 90), (int(self.x + gx), int(self.y + 14), 1, 2))
        if self.shield > 0:
            r = 16 + int(math.sin(self.t * 5) * 1)
            pygame.draw.circle(s, (120, 190, 255), (int(self.x), int(self.y)), r, 1)


class Wingman:
    """Неуязвимый ведомый, повторяющий манёвры игрока."""

    def __init__(self, world, plane_id, side=-1, mult=1.0):
        self.world = world
        self.sprite = assets.player[plane_id]
        self.side = side
        self.x = FIELD_W / 2 + side * 30
        self.y = H + 70
        self.t = random.uniform(0, 3)
        self.cd = 0.0
        self.mult = mult

    def update(self, dt, firing):
        p = self.world.player
        self.t += dt
        side = self.side
        tx = p.x + side * 30 + math.sin(self.t * 0.8) * 4
        if tx < 14 or tx > FIELD_W - 14:
            tx = p.x - side * 30
        ty = p.y + 18
        self.x += (tx - self.x) * min(1, dt * 3)
        self.y += (ty - self.y) * min(1, dt * 3)
        self.cd -= dt
        if firing and p.alive and self.cd <= 0:
            self.cd = 0.16
            for sgn in (-1, 1):
                self.world.pbullets.append(Bullet(self.x + sgn * 3, self.y - 10, UP, 400,
                                                  p.lo.dmg * 0.7 * self.mult, "mg"))

    def draw_shadow(self, s, off):
        sh = self.sprite.shadow
        s.blit(sh, (int(self.x - sh.get_width() / 2 + off[0]), int(self.y - sh.get_height() / 2 + off[1])))

    def draw(self, s):
        img = self.sprite.get(0, int(self.t * 30))
        s.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))
