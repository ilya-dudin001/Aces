"""Цели миссий: штурм, эскорт, оборона, перехват, разведка, охота."""
import math
import random
import pygame

from .. import assets, audio, font, data
from ..config import FIELD_W, H
from ..gfx import ground as G
from .entities import Effect, Bullet, AirEnemy, Debris

UP = -math.pi / 2


class Objective:
    """Базовая цель: штурм — уничтожить как можно больше и (если есть) босса."""
    name = "Штурм"

    def __init__(self, world, goal):
        self.w = world
        self.goal = goal
        self.failed = False
        self.fail_reason = ""

    def setup(self):
        pass

    def update(self, dt):
        pass

    def on_kill(self, e):
        pass

    def on_escape(self, e):
        pass

    def draw_ground(self, s):
        pass

    def draw_air(self, s):
        pass

    def hud(self):
        w = self.w
        return [("ЦЕЛЬ: ПРОРЫВ", None), (f"ПОРАЖЕНО {int(self.ratio() * 100)}%", min(1, self.ratio() / 0.6))]

    def ratio(self):
        w = self.w
        return w.kills / max(1, w.spawned)

    def success(self):
        return True

    def bonus(self):
        return self.ratio() >= 0.6

    @staticmethod
    def star_texts(m):
        return ["Победа", "Поражено 60% целей", "Потеряно < 50% брони"]

    def enemy_targets(self):
        """Дополнительные цели для вражеского огня (кроме игрока)."""
        return []


# ----------------------------------------------------------------------
class AllyBomber:
    is_air = True

    def __init__(self, world, aid, x, y, idx):
        self.w = world
        self.sp = assets.ally(aid)
        self.hp = self.max_hp = data.ALLIES[aid]["hp"] * 1.8 * (1 + 0.08 * world.level)
        self.x0, self.y0 = x, y
        self.x, self.y = x, y + 200
        self.idx = idx
        self.t = random.uniform(0, 5)
        self.dead = False
        self.r = 16
        self.cd = random.uniform(0.5, 1.2)
        self.flash = 0.0
        self.smoke_t = 0

    def update(self, dt):
        if self.dead:
            return
        self.t += dt
        ty = self.y0 + math.sin(self.t * 0.4 + self.idx) * 6
        self.x = self.x0 + math.sin(self.t * 0.3 + self.idx * 1.7) * 10
        self.y += (ty - self.y) * min(1, dt * 1.2)
        self.cd -= dt
        if self.cd <= 0:
            self.cd = 0.55
            best, bd = None, 150 ** 2
            for e in self.w.enemies:
                d = (e.x - self.x) ** 2 + (e.y - self.y) ** 2
                if not e.dead and d < bd and -10 < e.y < H:
                    best, bd = e, d
            if best:
                a = math.atan2(best.y - self.y, best.x - self.x) + random.uniform(-0.08, 0.08)
                b = Bullet(self.x, self.y - 8, a, 320, 3.0 + self.w.level * 0.6, "mg2")
                self.w.pbullets.append(b)
        if self.flash > 0:
            self.flash -= dt
        if self.hp < self.max_hp * 0.5:
            self.smoke_t -= dt
            if self.smoke_t <= 0:
                self.smoke_t = 0.1
                self.w.fx_air.append(Effect(assets.smoke, self.x + random.uniform(-14, 14), self.y + 6, fps=9,
                                            vy=50))

    def damage(self, v):
        if self.dead:
            return
        self.hp -= v
        self.flash = 0.05
        if self.hp <= 0:
            self.dead = True
            self.w.explode(self.x, self.y, "big")
            self.w.popup("БОМБАРДИРОВЩИК ПОТЕРЯН", self.x, self.y - 20, (255, 100, 80))

    def draw_shadow(self, s, off):
        if not self.dead:
            sh = self.sp.shadow
            s.blit(sh, (int(self.x - sh.get_width() / 2 + off[0] * 1.4), int(self.y - sh.get_height() / 2 + off[1] * 1.4)))

    def draw(self, s):
        if self.dead:
            return
        img = self.sp.get(0, int(self.t * 30))
        if self.flash > 0 and int(self.t * 30) % 2:
            img = assets.tint_of(img)
        s.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))


class Escort(Objective):
    name = "Эскорт"

    def setup(self):
        aid = self.w.m.get("allies") or "b17"
        self.allies = []
        n = 4
        for i in range(n):
            x = FIELD_W * (0.2 + 0.2 * i) + (i % 2) * 6
            y = H - 120 + (i % 2) * 34
            self.allies.append(AllyBomber(self.w, aid, x, y, i))
        self.need = self.goal.get("need", 2)

    def alive(self):
        return sum(1 for a in self.allies if not a.dead)

    def update(self, dt):
        for a in self.allies:
            a.update(dt)
        if self.alive() < self.need and not self.failed:
            self.failed = True
            self.fail_reason = "Бомбардировщики потеряны"

    def enemy_targets(self):
        return [a for a in self.allies if not a.dead]

    def draw_air(self, s):
        for a in self.allies:
            a.draw_shadow(s, (10, 16))
        for a in self.allies:
            a.draw(s)

    def hud(self):
        al = self.alive()
        out = [("ЦЕЛЬ: ЭСКОРТ", None), (f"БОМБАРДИРОВЩИКИ {al}/{len(self.allies)}", al / len(self.allies)),
               (f"НУЖНО НЕ МЕНЕЕ {self.need}", None)]
        for a in self.allies:
            out.append(("", max(0, a.hp / a.max_hp)))
        return out

    def success(self):
        return self.alive() >= self.need

    def bonus(self):
        return self.alive() == len(self.allies)

    @staticmethod
    def star_texts(m):
        return ["Сберечь не менее %d бомбардировщиков" % m["goal"].get("need", 2), "Сберечь всех", "Потеряно < 50% брони"]


class Defense(Objective):
    name = "Оборона"
    BOMBERS = {"ju87": 12, "ju88": 16, "he111": 20, "ju52": 10, "bf110": 8, "fw190": 5}

    def setup(self):
        self.hp = self.max_hp = float(self.goal.get("hp", 100))
        self.kind = self.goal.get("base", "convoy")
        self.surf = self._build()
        self.smoke_t = 0

    def _build(self):
        s = pygame.Surface((FIELD_W, 34), pygame.SRCALPHA)
        if self.kind == "convoy":
            for i, x in enumerate((30, 120, 210)):
                ship = pygame.transform.rotate(assets.g("ship", "cargo"), 90)
                s.blit(ship, (x - 10, 34 - ship.get_height() - 4 + (i % 2) * 3))
        elif self.kind == "trucks":
            s.fill((150, 150, 146), (0, 12, FIELD_W, 12))
            for x in range(10, FIELD_W, 34):
                t = pygame.transform.rotate(assets.g("truck", "winter", "truck"), -90)
                s.blit(t, (x, 13))
        else:  # bridge
            s.fill((90, 86, 80), (0, 8, FIELD_W, 20))
            for x in range(0, FIELD_W, 6):
                s.fill((120, 116, 108), (x, 8, 4, 2))
                s.fill((60, 58, 54), (x, 26, 4, 2))
            for x in range(20, FIELD_W, 48):
                s.fill((70, 68, 64), (x, 4, 4, 28))
        return s

    def on_escape(self, e):
        dmg = self.BOMBERS.get(getattr(e, "eid", ""), 0)
        if getattr(e, "is_air", False) and e.y > H - 10 and dmg:
            self.hp -= dmg
            x = max(10, min(FIELD_W - 10, e.x))
            self.w.explode(x, H - 18, "mid")
            self.w.popup(f"-{dmg}", x, H - 40, (255, 90, 70))
            if self.hp <= 0 and not self.failed:
                self.failed = True
                self.fail_reason = "Объект уничтожен"

    def update(self, dt):
        if self.hp < self.max_hp * 0.5:
            self.smoke_t -= dt
            if self.smoke_t <= 0:
                self.smoke_t = 0.2
                self.w.fx_air.append(Effect(assets.smoke, random.uniform(10, FIELD_W - 10), H - 16, fps=7, vy=-20))

    def draw_ground(self, s):
        s.blit(self.surf, (0, H - 34))
        if int(self.w.t * 2) % 2 == 0:
            pygame.draw.rect(s, (255, 220, 90), (1, H - 35, FIELD_W - 2, 34), 1)

    def hud(self):
        names = {"convoy": "КОНВОЙ", "trucks": "КОЛОННА", "bridge": "МОСТ"}
        return [("ЦЕЛЬ: ОБОРОНА", None), (f"{names.get(self.kind, 'ОБЪЕКТ')} {int(max(0, self.hp))}%",
                                          max(0, self.hp / self.max_hp)),
                ("НЕ ПРОПУСКАЙТЕ БОМБАРДИРОВЩИКИ", None)]

    def success(self):
        return self.hp > 0

    def bonus(self):
        return self.hp >= self.max_hp * 0.5

    @staticmethod
    def star_texts(m):
        return ["Объект уцелел", "Объект цел более чем на 50%", "Потеряно < 50% брони"]


class Intercept(Objective):
    name = "Перехват"
    KINDS = {"v1": ["v1"], "bombers": ["he111", "ju88"], "transports": ["ju52"]}

    def setup(self):
        self.kind = self.goal.get("kind", "bombers")
        self.need = self.goal.get("need", 0.7)
        self.total = 0
        self.downed = 0
        self.timer = 3.0

    def update(self, dt):
        w = self.w
        if w.state != "play":
            return
        self.timer -= dt
        if self.timer <= 0:
            if self.kind == "v1":
                self.timer = random.uniform(1.3, 2.4) / w.m["density"]
                n = random.choice((1, 1, 2))
                for i in range(n):
                    e = AirEnemy(w, "v1", random.uniform(20, FIELD_W - 20), -20 - i * 30, "dive", amp=3)
                    self._add(e)
            else:
                self.timer = random.uniform(3.5, 5.0) / w.m["density"]
                eid = random.choice(self.KINDS[self.kind])
                n = random.choice((1, 2)) if eid != "ju52" else random.choice((2, 3))
                for i in range(n):
                    e = AirEnemy(w, eid, FIELD_W * (0.25 + 0.5 * i / max(1, n - 1)) if n > 1 else
                                 random.uniform(60, FIELD_W - 60), -40 - i * 24, "bomber", phase=i,
                                 spd=1.5 if eid == "ju52" else 1.3)
                    self._add(e)

    def _add(self, e):
        self.w.enemies.append(e)
        self.w.spawned += 1
        self.total += 1
        e.obj_target = True
        e.target_mark = True

    def on_kill(self, e):
        if getattr(e, "obj_target", False):
            self.downed += 1
            if getattr(e, "eid", "") == "v1":
                self.w.stat("v1")

    def ratio(self):
        return self.downed / max(1, self.total)

    def hud(self):
        r = self.ratio()
        return [("ЦЕЛЬ: ПЕРЕХВАТ", None), (f"СБИТО {self.downed}/{self.total}", r),
                (f"НУЖНО {int(self.need * 100)}%  СЕЙЧАС {int(r * 100)}%", None)]

    def success(self):
        return self.total > 0 and self.ratio() >= self.need

    def bonus(self):
        return self.ratio() >= 0.9

    @staticmethod
    def star_texts(m):
        return ["Сбить %d%% целей" % int(m["goal"].get("need", 0.7) * 100), "Сбить 90% целей",
                "Потеряно < 50% брони"]


class Recon(Objective):
    name = "Разведка"

    def setup(self):
        w = self.w
        self.need = self.goal.get("need", 5)
        n = self.goal.get("spawn", self.need + 1)
        L = int(w.duration * w.base_scroll)
        self.marks = []
        mm = w.terrain.matmap
        for i in range(n):
            wy = int(L * (i + 0.8) / (n + 0.3)) + 200
            x = random.uniform(40, FIELD_W - 40)
            for _ in range(10):
                yi, xi = wy // 4, int(x) // 4
                if 0 <= yi < mm.shape[0] and mm[yi, xi] != 1:
                    break
                x = random.uniform(40, FIELD_W - 40)
            self.marks.append(dict(x=x, wy=wy, t=0.0, done=False, missed=False))
            for dx in (-34, 34):
                w.extra_ground.append((wy + random.randint(-20, 20), "flak", dict(x=max(16, min(FIELD_W - 16, x + dx)))))
        self.photos = 0

    def update(self, dt):
        w = self.w
        p = w.player
        for m in self.marks:
            if m["done"] or m["missed"]:
                continue
            y = w.sy(m["wy"])
            if y > H + 20:
                m["missed"] = True
                continue
            if p.alive and (p.x - m["x"]) ** 2 + (p.y - y) ** 2 < 26 ** 2:
                m["t"] += dt
                if m["t"] >= 1.0:
                    m["done"] = True
                    self.photos += 1
                    w.stat("photos")
                    w.flash_white = 0.08
                    audio.play("click")
                    audio.play("power", 0.6)
                    w.popup(f"СНИМОК {self.photos}/{self.need}", m["x"], y - 22, (140, 220, 255), big=True)
                    w.score += 2500
            else:
                m["t"] = max(0.0, m["t"] - dt * 0.5)

    def draw_ground(self, s):
        w = self.w
        for m in self.marks:
            if m["done"] or m["missed"]:
                continue
            y = int(w.sy(m["wy"]))
            if not -30 < y < H + 30:
                continue
            x = int(m["x"])
            r = 22 + int(math.sin(w.t * 6) * 2)
            col = (255, 230, 90)
            for k in range(4):
                a = k * math.pi / 2 + w.t
                for j in range(6):
                    aa = a + j * 0.05
                    s.set_at((int(x + math.cos(aa) * r), int(y + math.sin(aa) * r)), col)
            pygame.draw.line(s, col, (x - 4, y), (x + 4, y))
            pygame.draw.line(s, col, (x, y - 4), (x, y + 4))
            if m["t"] > 0:
                n = int(24 * m["t"])
                for j in range(n):
                    aa = -math.pi / 2 + j / 24 * math.pi * 2
                    s.fill((140, 220, 255), (int(x + math.cos(aa) * (r - 4)), int(y + math.sin(aa) * (r - 4)), 2, 2))

    def hud(self):
        return [("ЦЕЛЬ: РАЗВЕДКА", None), (f"СНИМКИ {self.photos}/{self.need}", min(1, self.photos / self.need)),
                ("ЗАВИСНИТЕ НАД МЕТКОЙ 1 С", None)]

    def success(self):
        return self.photos >= self.need

    def bonus(self):
        return self.photos == len(self.marks)

    @staticmethod
    def star_texts(m):
        return ["Сделать %d снимков" % m["goal"].get("need", 5), "Сфотографировать все цели",
                "Потеряно < 50% брони"]


class Hunt(Objective):
    name = "Охота"
    NAMES = {"radar": "РАДАРЫ", "tiger": "ТИГРЫ", "loco": "ПАРОВОЗЫ", "fuel": "СКЛАДЫ ГСМ", "me262": "ME 262"}

    def setup(self):
        w = self.w
        self.kind = self.goal["kind"]
        self.need = self.goal["need"]
        self.n = self.goal.get("spawn", self.need + 2)
        self.killed = 0
        L = int(w.duration * w.base_scroll)
        self.air_times = []
        for i in range(self.n):
            frac = (i + 0.6) / (self.n + 0.2)
            if self.kind == "me262":
                self.air_times.append(w.duration * frac)
                continue
            wy = int(L * frac) + 300
            if self.kind == "loco":
                w.extra_ground.append((wy, "loco_train", {}))
            elif self.kind == "tiger" and w.terrain.road_x is not None:
                w.extra_ground.append((wy, "tiger", dict(x=float(w.terrain.road_x[min(wy, len(w.terrain.road_x) - 1)]),
                                                         follow="road", speed=-8, hunt=True)))
            else:
                w.extra_ground.append((wy, self.kind, dict(x=random.uniform(30, FIELD_W - 30), hunt=True)))
        self.air_i = 0

    def register(self, unit):
        if unit.kind == self.kind and not getattr(unit, "obj_target", False):
            unit.obj_target = True
            unit.target_mark = True

    def update(self, dt):
        w = self.w
        while self.air_i < len(self.air_times) and w.t - 1.5 >= self.air_times[self.air_i]:
            self.air_i += 1
            e = AirEnemy(w, "me262", random.uniform(40, FIELD_W - 40), -30, "strafe", stop_y=random.uniform(50, 110),
                         hold=4.0)
            w.enemies.append(e)
            w.spawned += 1
            e.obj_target = True
            e.target_mark = True

    def on_kill(self, e):
        if getattr(e, "obj_target", False):
            self.killed += 1
            self.w.popup(f"ЦЕЛЬ {self.killed}/{self.need}", e.x, e.y - 24, (255, 220, 90), big=True)

    def hud(self):
        return [("ЦЕЛЬ: ОХОТА", None), (f"{self.NAMES.get(self.kind, 'ЦЕЛИ')} {self.killed}/{self.need}",
                                       min(1, self.killed / self.need)), ("ЦЕЛИ ОТМЕЧЕНЫ РАМКОЙ", None)]

    def success(self):
        return self.killed >= self.need

    def bonus(self):
        return self.killed >= self.n

    @staticmethod
    def star_texts(m):
        g = m["goal"]
        return ["Уничтожить %d целей" % g["need"], "Уничтожить все %d" % g.get("spawn", g["need"] + 2),
                "Потеряно < 50% брони"]


TYPES = {"assault": Objective, "escort": Escort, "defense": Defense, "intercept": Intercept, "recon": Recon,
         "hunt": Hunt}


def star_texts(m):
    return TYPES[m["type"]].star_texts(m)
