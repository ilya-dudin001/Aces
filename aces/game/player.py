"""Самолёт игрока, его вооружение и ведомый."""
import math
import random

from .. import assets, audio
from ..config import FIELD_W, H
from .entities import Bullet, Bomb, Effect

UP = -math.pi / 2


class Player:
    def __init__(self, world, lo):
        self.world = world
        self.lo = lo
        self.sprite = assets.player[lo.id]
        self.x = FIELD_W / 2
        self.y = H + 40
        self.hp = lo.max_hp
        self.alive = True
        self.power = 1 if lo.has("sync") else 0
        self.fire_cd = 0.0
        self.alt = 0
        self.special_cd = 1.0
        self.module_rocket_cd = 2.5
        self.tail_cd = 0.4
        self.strikes = lo.strikes
        self.invuln = 2.0
        self.bank = 0.0
        self.t = 0.0
        self.wep = 1.0
        self.wep_on = False
        self.no_hit_t = 0.0
        self.ext_used = False
        self.chance_used = False
        self.intro = True
        self.dmg_taken_total = 0.0
        self.muzzle = 0.0

    @property
    def hitr(self):
        return self.lo.hitbox

    def update(self, dt, inp, autofire):
        w = self.world
        self.t += dt
        if not self.alive:
            return
        if self.intro:
            self.y -= 120 * dt
            if self.y <= H - 70:
                self.intro = False
            return
        dx, dy = inp.axis()
        spd = self.lo.speed
        self.wep_on = False
        if self.lo.has("wep"):
            if inp.held("wep") and self.wep > 0.02:
                spd *= 1.45
                self.wep = max(0.0, self.wep - dt / 2.5)
                self.wep_on = True
                if random.random() < 0.5:
                    w.fx_air.append(Effect(assets.smoke_light, self.x, self.y + 12, fps=16, vy=60))
            else:
                self.wep = min(1.0, self.wep + dt / 6.0)
        mag = math.hypot(dx, dy)
        if mag > 1:
            dx, dy = dx / mag, dy / mag
        # Управление мышью: зажатая ЛКМ ведёт самолёт к курсору
        if inp.mouse_held and inp.mouse is not None:
            from ..config import FIELD_X
            mx, my = inp.mouse[0] - FIELD_X, inp.mouse[1] - 18
            ddx, ddy = mx - self.x, my - self.y
            d = math.hypot(ddx, ddy)
            if d > 2:
                k = min(1.0, d / 30)
                dx, dy = ddx / d * k, ddy / d * k
        vx = dx * spd
        self.x += vx * dt
        self.y += dy * spd * dt
        self.x = max(10, min(FIELD_W - 10, self.x))
        self.y = max(16, min(H - 14, self.y))
        target_bank = -1 if vx < -20 else (1 if vx > 20 else 0)
        self.bank += (target_bank - self.bank) * min(1, dt * 10)
        # Оружие
        firing = autofire or inp.held("fire") or inp.mouse_held
        self.fire_cd -= dt
        if firing and self.fire_cd <= 0:
            self.fire_cd = 1.0 / self.lo.rof
            self.shoot()
        self.special_cd -= dt
        if self.special_cd <= 0 and (firing or self.lo.special == "bombs"):
            self.fire_special()
        if self.lo.has("rockets"):
            self.module_rocket_cd -= dt
            if self.module_rocket_cd <= 0:
                self.module_rocket_cd = 2.5
                self.launch_rockets(2, self.lo.dmg * 3.5)
        if self.lo.has("tailgun"):
            self.tail_cd -= dt
            if self.tail_cd <= 0:
                self.tail_cd = 0.32
                self.tail_gunner()
        if inp.pressed("strike"):
            w.air_strike()
        # Защита и ремонт
        if self.invuln > 0:
            self.invuln -= dt
        self.no_hit_t += dt
        if self.lo.has("repair") and self.no_hit_t > 3 and self.hp < self.lo.max_hp:
            self.hp = min(self.lo.max_hp, self.hp + self.lo.max_hp * 0.02 * dt)
        if self.muzzle > 0:
            self.muzzle -= dt
        # Дым при повреждениях
        if self.hp < self.lo.max_hp * 0.35 and random.random() < 0.3:
            w.fx_air.append(Effect(assets.smoke, self.x + random.uniform(-3, 3), self.y + 4, fps=10, vy=50))

    # --------------------------------------------------------------
    def _bullet(self, x, y, ang, kind, dmg, spd=420):
        lo = self.lo
        b = Bullet(x, y, ang, spd * lo.bullet_speed, dmg, kind)
        if random.random() < lo.crit:
            b.crit = True
            b.dmg *= lo.crit_mult
        if lo.has("explosive") and random.random() < 0.2:
            b.explosive = True
        if lo.pierce and kind == "cannon":
            b.pierce = 1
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
        if g == "mg" or g == "mixed":
            mg_n = n if g == "mg" else max(1, n - 1)
            if g == "mixed":
                if self.alt:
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
        elif g == "cannon" or g == "jet":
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
        # Бортовые огневые точки (вооружение ур.5)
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

    def launch_rockets(self, n, dmg):
        w = self.world
        targets = [e for e in w.enemies + w.ground if not e.dead and -10 < e.y < H - 20]
        audio.play("rocket", 0.6)
        for i in range(n):
            side = -1 if i % 2 == 0 else 1
            b = Bullet(self.x + side * (8 + i // 2 * 4), self.y - 4, UP + side * 0.25, 160, dmg, "rocket")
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
            self._bullet(self.x, self.y + 8, a + random.uniform(-0.05, 0.05), "mg2", self.lo.dmg * 0.7, 360)

    def hit(self, dmg):
        if self.invuln > 0 or not self.alive or self.intro:
            return False
        w = self.world
        dmg *= self.lo.dmg_taken
        self.hp -= dmg
        self.dmg_taken_total += dmg
        self.invuln = self.lo.invuln
        self.no_hit_t = 0
        if self.power > 0 and not self.lo.has("sync"):
            self.power -= 1
        w.shake(4)
        audio.play("hurt")
        if self.lo.has("extinguisher") and not self.ext_used and 0 < self.hp < self.lo.max_hp * 0.25:
            self.ext_used = True
            self.hp += self.lo.max_hp * 0.35
            w.popup("ПОЖАР ПОТУШЕН", self.x, self.y - 20, (120, 200, 255))
        if self.hp <= 0:
            if self.lo.has("parachute") and not self.chance_used:
                self.chance_used = True
                self.hp = self.lo.max_hp * 0.5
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
        if self.invuln > 0 and not self.intro and int(self.t * 20) % 2:
            return
        b = int(round(self.bank))
        img = self.sprite.get(b, int(self.t * 30))
        s.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))
        if self.muzzle > 0:
            m = assets.bul["muzzle"]
            for gx, gy in self.sprite.guns[:4]:
                s.blit(m, (int(self.x + gx - 2), int(self.y + gy - 4)))
        if self.wep_on:
            for gx, gy in self.sprite.engines:
                s.fill((255, 200, 90), (int(self.x + gx), int(self.y + 14), 1, 2))


class Wingman:
    """Неуязвимый ведомый, повторяющий манёвры игрока."""

    def __init__(self, world, plane_id):
        self.world = world
        self.sprite = assets.player[plane_id]
        self.x = FIELD_W / 2 - 30
        self.y = H + 70
        self.t = 0.0
        self.cd = 0.0

    def update(self, dt, firing):
        p = self.world.player
        self.t += dt
        tx, ty = p.x - 30 + math.sin(self.t * 0.8) * 4, p.y + 18
        if tx < 14:
            tx = p.x + 30
        self.x += (tx - self.x) * min(1, dt * 3)
        self.y += (ty - self.y) * min(1, dt * 3)
        self.cd -= dt
        if firing and p.alive and self.cd <= 0:
            self.cd = 0.16
            for sgn in (-1, 1):
                self.world.pbullets.append(Bullet(self.x + sgn * 3, self.y - 10, UP, 400, p.lo.dmg * 0.7, "mg"))

    def draw_shadow(self, s, off):
        sh = self.sprite.shadow
        s.blit(sh, (int(self.x - sh.get_width() / 2 + off[0]), int(self.y - sh.get_height() / 2 + off[1])))

    def draw(self, s):
        img = self.sprite.get(0, int(self.t * 30))
        s.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))
