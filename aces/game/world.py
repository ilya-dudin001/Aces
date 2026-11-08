"""Игровой мир миссии: прокрутка, спавн, столкновения, состояния."""
import math
import random
import pygame

from .. import assets, audio, data, font
from ..config import FIELD_W, H
from ..gfx import terrain as TR
from ..gfx import ground as G
from .entities import Effect, Debris, Text, Pickup, GroundUnit, Wreck, AirEnemy, Bullet
from .player import Player, Wingman
from .bosses import Boss
from . import levelgen

ARMOR_THEATER = {"channel": "grey", "normandy": "green", "desert": "desert", "steppe": "green",
                 "winter": "winter", "fjord": "grey", "industrial": "grey", "city": "grey"}
GROUND_BOSSES = ("train", "maus", "battleship", "flaktower")


class World:
    def __init__(self, mission, loadout, difficulty=1, seed=None):
        self.m = mission
        self.lo = loadout
        mi = mission["id"] - 1
        self.diff = dict(data.DIFFICULTY[difficulty])
        self.diff["fire"] *= 1 + 0.07 * mi
        self.diff["dmg"] *= 1 + 0.10 * mi
        self.diff["bullet"] *= 1 + 0.03 * mi
        self.hp_scale = 2.5 * 1.22 ** mi
        self.coin_scale = 1 + 0.25 * mi
        self.bullet_speed = self.diff["bullet"] * loadout.enemy_bullet_mult
        self.theater = mission.get("theater")
        self.armor_theater = ARMOR_THEATER.get(mission["theme"], "grey")
        seed = seed if seed is not None else mission["id"] * 7919 + 13
        self.rnd = random.Random(seed)
        self.duration = mission["duration"]
        length = int(self.duration * levelgen.SCROLL) + H + 2600
        self.terrain = TR.generate(mission["theme"], length, FIELD_W, seed=seed)
        if mission.get("theater") == "night":
            self.terrain.surface.fill((120, 118, 160), special_flags=pygame.BLEND_MULT)
        self.scroll = 0.0
        self.scroll_v = levelgen.SCROLL
        self.t = 0.0
        self.player = Player(self, loadout)
        self.wingman = Wingman(self, "spitfire" if loadout.id != "spitfire" else "hurricane") if loadout.wingman else None
        self.enemies = []
        self.ground = []
        self.wrecks = []
        self.decals = []
        self.pbullets = []
        self.ebullets = []
        self.bombs = []
        self.pickups = []
        self.fx_air = []
        self.fx_ground = []
        self.texts = []
        self.timers = []
        self.groups = {}
        self.warn_x = []
        from .entities import prewarm
        kinds = {k for k, _ in mission["ground"]}
        if "loco" in kinds:
            kinds |= {"boxcar", "flakcar"}
        prewarm(kinds, self.armor_theater)
        for eid, _ in mission["air"]:
            assets.enemy(eid, self.theater)
        Boss(self, mission["boss"])  # прогрев спрайтов босса
        self.waves = levelgen.air_waves(mission, self.rnd)
        self.gspawns = levelgen.ground_spawns(mission, self.terrain, self.rnd)
        self.wave_i = 0
        self.g_i = 0
        self.boss = None
        self.state = "intro"
        self.state_t = 0.0
        self.score = 0
        self.coins = 0
        self.kills = 0
        self.spawned = 0
        self.ground_kills = 0
        self.combo = 0
        self.combo_t = 0.0
        self.max_combo = 0
        self.shake_amt = 0.0
        self.strike_fx = 0.0
        self.strike_planes = []
        self.supply_t = 40.0
        self.banner = ("ВЫЛЕТ", mission["name"])
        self.banner_t = 3.0
        self.result = None
        self.clouds = []
        for i in range(5):
            self._new_cloud(self.rnd.uniform(-60, H))
        self.flash_white = 0.0

    # ---------- утилиты ----------
    def sy(self, wy):
        return H - (wy - self.scroll)

    def later(self, delay, fn):
        self.timers.append([delay, fn])

    def shake(self, amt):
        self.shake_amt = max(self.shake_amt, amt)

    def popup(self, txt, x, y, col=(255, 230, 120), big=False):
        self.texts.append(Text(txt, x, y, col, big))

    def explode(self, x, y, size="small", sound=True, ground=False):
        fr = assets.explosions[size]
        self.fx_air.append(Effect(fr, x, y, fps=16 if size != "big" else 12, ground=ground))
        n = {"tiny": 4, "small": 10, "mid": 18, "big": 30}[size]
        for _ in range(n):
            col = random.choice([(255, 220, 120), (240, 140, 50), (90, 90, 90), (60, 60, 60)])
            self.fx_air.append(Debris(x, y, col, speed=60 + n * 4, life=0.7))
        if sound:
            audio.play({"tiny": "small_boom", "small": "boom", "mid": "boom", "big": "big_boom"}[size])
        if size in ("mid", "big"):
            self.shake(3 if size == "mid" else 7)

    def clear_bullets(self):
        for b in self.ebullets:
            self.fx_air.append(Effect(assets.pickups["silver"][:1] * 2, b.x, b.y, fps=12))
        self.ebullets.clear()

    def _new_cloud(self, y=None):
        i = self.rnd.randrange(len(assets.clouds))
        high = self.rnd.random() < 0.3
        self.clouds.append([self.rnd.uniform(-40, FIELD_W - 30), y if y is not None else -80, i,
                            self.rnd.uniform(1.3, 1.9) if not high else 2.6, high])

    # ---------- основной цикл ----------
    def update(self, dt, inp, autofire=True):
        self.t += dt
        self.state_t += dt
        st = self.state
        # прокрутка
        target_v = levelgen.SCROLL
        if self.boss is not None and self.boss.ground and self.boss.y >= self.boss.enter_y - 60:
            target_v = 0.0
        self.scroll_v += (target_v - self.scroll_v) * min(1, dt * 0.8)
        max_scroll = self.terrain.length - H - 2
        if self.scroll + self.scroll_v * dt > max_scroll:
            self.scroll_v = 0
        self.scroll += self.scroll_v * dt
        if self.banner_t > 0:
            self.banner_t -= dt
        # таймеры
        for tm in self.timers[:]:
            tm[0] -= dt
            if tm[0] <= 0:
                self.timers.remove(tm)
                tm[1]()
        # состояния
        if st == "intro":
            if self.state_t > 1.5:
                self.state, self.state_t = "play", 0.0
        elif st == "play":
            lt = self.t - 1.5
            while self.wave_i < len(self.waves) and self.waves[self.wave_i][0] <= lt:
                _, eid, form, p = self.waves[self.wave_i]
                lst = levelgen.spawn_formation(self, eid, form, p)
                self.spawned += len(lst)
                self.wave_i += 1
            if lt >= self.duration:
                self.state, self.state_t = "warn", 0.0
        elif st == "warn":
            if self.state_t > 1.0 and self.state_t - dt <= 1.0:
                audio.play("alarm")
                audio.music("boss")
                self.banner = ("ВНИМАНИЕ!", data.BOSS_NAMES[self.m["boss"]])
                self.banner_t = 3.0
            if self.state_t > 4.0:
                self.boss = Boss(self, self.m["boss"])
                self.state, self.state_t = "boss", 0.0
        elif st == "clear":
            if self.state_t > 4.0 and self.result is None:
                self.finish(True)
        elif st == "dead":
            if self.state_t > 2.8 and self.result is None:
                self.finish(False)
        # наземные цели
        while self.g_i < len(self.gspawns) and self.gspawns[self.g_i][0] <= self.scroll + H + 60:
            wy, kind, p = self.gspawns[self.g_i]
            self.g_i += 1
            if st not in ("intro", "play"):
                continue
            follow = None
            if p.get("follow") == "road":
                follow = self.terrain.road_x
            elif p.get("follow") == "rail":
                follow = self.terrain.rail_x
            u = GroundUnit(self, kind, p["x"], wy, angle=p.get("angle", 180), speed=p.get("speed", 0),
                           follow=follow, theater=self.armor_theater)
            self.ground.append(u)
            self.spawned += 1
        # снабжение
        if self.lo.has("supply") and st in ("play", "boss"):
            self.supply_t -= dt
            if self.supply_t <= 0:
                self.supply_t = 40
                k = random.choice(("power", "repair", "strike", "medal"))
                p = Pickup(k, random.uniform(40, FIELD_W - 40), -10)
                p.vy = 40
                self.pickups.append(p)
                self.popup("СБРОС СНАБЖЕНИЯ", FIELD_W / 2, 40, (140, 220, 140))
        # обновление объектов
        self.player.update(dt, inp, autofire)
        if self.wingman:
            self.wingman.update(dt, autofire or inp.held("fire"))
        for e in self.enemies:
            e.update(dt)
        for g in self.ground:
            g.update(dt)
        if self.boss:
            self.boss.update(dt)
        for b in self.pbullets:
            b.update(dt, self)
        for b in self.ebullets:
            b.update(dt)
            if b.y < -20 or b.y > H + 20 or b.x < -20 or b.x > FIELD_W + 20:
                b.dead = True
        for b in self.bombs:
            b.update(dt, self)
        for p in self.pickups:
            p.update(dt, self)
        for lst in (self.fx_air, self.fx_ground, self.texts):
            for f in lst:
                f.update(dt, self.scroll_v)
        for wr in self.wrecks:
            wr.update(dt)
        for d in self.decals:
            d[1] += self.scroll_v * dt
        for wx in self.warn_x:
            wx[1] -= dt
        self.warn_x = [w for w in self.warn_x if w[1] > 0]
        for c in self.clouds:
            c[1] += (self.scroll_v * c[3] + 6) * dt
        self.clouds = [c for c in self.clouds if c[1] < H + 40]
        if len(self.clouds) < 5 and self.rnd.random() < dt * 0.4:
            self._new_cloud()
        if self.combo_t > 0:
            self.combo_t -= dt
            if self.combo_t <= 0:
                self.combo = 0
        if self.shake_amt > 0:
            self.shake_amt = max(0, self.shake_amt - dt * 18)
        if self.strike_fx > 0:
            self.strike_fx -= dt
        for sp in self.strike_planes:
            sp[1] -= 260 * dt
        self.strike_planes = [s for s in self.strike_planes if s[1] > -80]
        if self.flash_white > 0:
            self.flash_white -= dt
        self.collide()
        # очистка
        for e in self.enemies:
            if e.dead and e.escaped:
                pass
        self.enemies = [e for e in self.enemies if not e.dead]
        self.ground = [g for g in self.ground if not g.dead]
        self.wrecks = [w for w in self.wrecks if not w.dead]
        self.pbullets = [b for b in self.pbullets if not b.dead]
        self.ebullets = [b for b in self.ebullets if not b.dead]
        self.bombs = [b for b in self.bombs if not b.dead]
        self.pickups = [p for p in self.pickups if not p.dead]
        self.fx_air = [f for f in self.fx_air if not f.dead]
        self.fx_ground = [f for f in self.fx_ground if not f.dead]
        self.texts = [t for t in self.texts if not t.dead]
        self.decals = [d for d in self.decals if d[1] < H + 30]
        if len(self.fx_air) > 500:
            self.fx_air = self.fx_air[-500:]

    # ---------- столкновения и урон ----------
    def _mult(self, target, b):
        lo = self.lo
        m = 1.0
        if target.is_air:
            m *= lo.air_mult
        else:
            m *= lo.ground_mult
        if getattr(target, "armored", False):
            m *= lo.armor_mult
        if getattr(target, "heavy", False) or isinstance(target, Boss):
            m *= lo.boss_mult
        return m

    def _apply(self, target, b, dmg):
        if self.lo.has("incendiary") and not isinstance(target, Boss):
            target.burn = 3.0
            target.burn_dps = max(target.burn_dps, b.dmg * 0.2)
        if b.crit and random.random() < 0.06:
            self.popup("КРИТ!", b.x, b.y - 6, (255, 120, 80))
        if b.explosive:
            self.fx_air.append(Effect(assets.explosions["tiny"], b.x, b.y, fps=22))
            for e in self.enemies + self.ground:
                if e is not target and not e.dead and (e.x - b.x) ** 2 + (e.y - b.y) ** 2 < 18 ** 2:
                    e.damage(b.dmg * 0.5)

    def collide(self):
        p = self.player
        boss = self.boss
        targets = self.enemies + self.ground
        for b in self.pbullets:
            if b.dead:
                continue
            for e in targets:
                if e.dead or e is b.hit:
                    continue
                if not b.air and e.is_air:
                    continue
                ey = e.y
                if ey < -30:
                    continue
                rr = e.r + b.r
                if (e.x - b.x) ** 2 + (ey - b.y) ** 2 < rr * rr:
                    dmg = b.dmg * self._mult(e, b)
                    self._apply(e, b, dmg)
                    e.damage(dmg)
                    self._hit_fx(b, e)
                    if b.pierce > 0:
                        b.pierce -= 1
                        b.hit = e
                    else:
                        b.dead = True
                    break
            if not b.dead and boss is not None and boss.y > -40:
                h = boss.hit_test(b.x, b.y, b.r)
                if h is not None:
                    dmg = b.dmg * self._mult(boss, b)
                    if h is boss:
                        boss.damage(dmg)
                    else:
                        boss.damage_part(h, dmg)
                    self._apply(boss, b, dmg)
                    self._hit_fx(b, boss)
                    b.dead = True
        if not p.alive or p.intro:
            return
        hr = p.hitr
        for b in self.ebullets:
            rr = b.r + hr
            if (b.x - p.x) ** 2 + (b.y - p.y) ** 2 < rr * rr:
                if p.hit(b.dmg):
                    b.dead = True
                    self.explode(p.x, p.y, "tiny", sound=False)
                    break
                b.dead = True
        for e in self.enemies:
            rr = e.r * 0.6 + hr
            if not e.dead and (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < rr * rr:
                if p.hit(18 * self.diff["dmg"]):
                    e.damage(40)
        if boss is not None and not boss.ground and boss.dying <= 0:
            if boss.hit_test(p.x, p.y, hr) is boss and p.hit(20 * self.diff["dmg"]):
                pass
        for pk in self.pickups:
            if (pk.x - p.x) ** 2 + (pk.y - p.y) ** 2 < 14 ** 2:
                pk.dead = True
                self.collect(pk)

    def _hit_fx(self, b, e):
        if random.random() < 0.5:
            for _ in range(2):
                self.fx_air.append(Debris(b.x, b.y, (255, 230, 150), speed=50, life=0.25))
        audio.play("hit_metal" if getattr(e, "armored", False) else "hit", 0.6)

    def ground_blast(self, x, y, radius, dmg):
        self.explode(x, y, "small", sound=True)
        self.decals.append([assets.g("crater", 7, int(x) % 50), y, x])
        for g in self.ground:
            if not g.dead and (g.x - x) ** 2 + (g.y - y) ** 2 < (radius + g.r) ** 2:
                g.damage(dmg * self.lo.ground_mult * (self.lo.armor_mult if g.armored else 1))
        boss = self.boss
        if boss is not None and boss.ground:
            h = boss.hit_test(x, y, radius)
            if h is boss:
                boss.damage(dmg * self.lo.boss_mult)
            elif h is not None:
                boss.damage_part(h, dmg * self.lo.boss_mult)

    def air_strike(self):
        p = self.player
        if p.strikes <= 0 or not p.alive or self.state in ("clear", "dead"):
            audio.play("deny")
            return
        p.strikes -= 1
        p.invuln = max(p.invuln, 1.2)
        audio.play("strike")
        self.strike_fx = 1.2
        self.flash_white = 0.15
        for i in range(3):
            self.strike_planes.append([FIELD_W * (0.25 + i * 0.25), H + 40 + abs(i - 1) * 30])
        self.clear_bullets()
        dmg = self.lo.dmg * 12 * self.lo.strike_dmg + 40
        for i in range(10):
            def boom(i=i):
                x = random.uniform(20, FIELD_W - 20)
                y = random.uniform(30, H - 40)
                self.explode(x, y, random.choice(("small", "mid")), sound=(i % 3 == 0))
            self.later(0.25 + i * 0.07, boom)

        def hit_all():
            for e in self.enemies + self.ground:
                if not e.dead and -10 < e.y < H:
                    e.damage(dmg)
            if self.boss is not None:
                self.boss.damage(dmg * 0.6)
        self.later(0.5, hit_all)

    # ---------- события ----------
    def on_kill(self, e):
        self.kills += 1
        self.combo = min(self.combo + 1, 99)
        self.combo_t = 1.6
        self.max_combo = max(self.max_combo, self.combo)
        mult = 1 + min(self.combo, 30) // 6
        sc = e.d["score"] * mult
        self.score += sc
        big = getattr(e, "heavy", False)
        size = "mid" if big else "small"
        if not e.is_air:
            self.ground_kills += 1
            if e.kind == "fuel":
                size = "big"
                self.later(0.2, lambda: self.explode(e.x + 10, e.y - 6, "mid"))
            self.wrecks.append(Wreck(self, e))
        self.explode(e.x, e.y, size, ground=not e.is_air)
        if mult > 1:
            self.popup(f"{sc}", e.x, e.y - 12, (255, 210, 90))
        # монеты
        val = e.d["coins"] * self.diff["coins"] * self.coin_scale
        n_gold = int(val // 10)
        rest = val - n_gold * 10
        n_gold = min(n_gold, 8)
        for i in range(n_gold):
            self.pickups.append(Pickup("coin", e.x + random.uniform(-6, 6), e.y + random.uniform(-6, 6), 10))
        if rest >= 3 or n_gold == 0:
            self.pickups.append(Pickup("silver", e.x, e.y, max(3, int(rest))))
        # бонусы
        dm = self.lo.drop_mult
        r = random.random()
        chance = (0.25 if big else 0.05) * dm
        if r < chance:
            k = random.choices(("power", "repair", "strike", "medal"), (4, 3, 1, 2))[0]
            if k == "power" and self.player.power >= 2:
                k = "medal"
            self.pickups.append(Pickup(k, e.x, e.y))
        # формация уничтожена целиком
        g = getattr(e, "group", None)
        if g is not None and g in self.groups:
            self.groups[g] -= 1
            if self.groups[g] <= 0:
                del self.groups[g]
                k = "power" if self.player.power < 2 else "medal"
                self.pickups.append(Pickup(k, e.x, e.y))
                self.popup("ЗВЕНО УНИЧТОЖЕНО", e.x, e.y - 20, (140, 220, 255))

    def on_part_destroyed(self, boss, part):
        self.score += 1500
        self.popup("+1500", part.x, part.y - 10, (255, 210, 90))
        for _ in range(3):
            self.pickups.append(Pickup("coin", part.x, part.y, 10))

    def on_boss_dead(self, boss):
        self.score += 20000
        self.kills += 1
        for _ in range(25):
            self.pickups.append(Pickup("coin", boss.x + random.uniform(-40, 40), boss.y + random.uniform(-30, 30), 20))
        self.pickups.append(Pickup("medal", boss.x, boss.y))
        self.boss = None
        self.state, self.state_t = "clear", 0.0
        self.banner = ("ЦЕЛЬ УНИЧТОЖЕНА", "Миссия выполнена!")
        self.banner_t = 4.0
        audio.music(None)
        audio.play("victory")

    def player_dead(self):
        p = self.player
        self.explode(p.x, p.y, "big")
        self.state, self.state_t = "dead", 0.0
        self.banner = ("САМОЛЁТ СБИТ", "Миссия провалена")
        self.banner_t = 4.0
        audio.music(None)
        self.later(1.0, lambda: audio.play("fail"))

    def collect(self, pk):
        p = self.player
        k = pk.kind
        if k in ("coin", "silver"):
            v = pk.value * self.lo.coin_mult
            self.coins += v
            self.score += int(pk.value * 5)
            audio.play("coin", 0.5)
        elif k == "power":
            if p.power < 2:
                p.power += 1
                self.popup("УСИЛЕНИЕ!", p.x, p.y - 20, (255, 120, 100))
            else:
                self.score += 2000
                self.popup("+2000", p.x, p.y - 20)
            audio.play("power")
        elif k == "repair":
            heal = p.lo.max_hp * 0.25 * p.lo.repair_mult
            p.hp = min(p.lo.max_hp, p.hp + heal)
            self.popup("РЕМОНТ", p.x, p.y - 20, (120, 230, 120))
            audio.play("repair")
        elif k == "strike":
            p.strikes = min(p.strikes + 1, 9)
            self.popup("+АВИАУДАР", p.x, p.y - 20, (120, 170, 255))
            audio.play("power")
        elif k == "medal":
            self.score += 5000
            self.popup("+5000", p.x, p.y - 20, (255, 230, 120))
            audio.play("power")

    def finish(self, victory):
        p = self.player
        dmg_frac = p.dmg_taken_total / max(1.0, p.lo.max_hp)
        ratio = self.kills / max(1, self.spawned + (1 if victory else 0))
        stars = 0
        if victory:
            stars = 1 + (ratio >= 0.6) + (dmg_frac <= 0.5)
        reward = 0
        if victory:
            reward = self.m["reward"] * (0.6 + 0.2 * stars) * self.lo.reward_mult * self.diff["coins"]
        self.result = dict(victory=victory, score=self.score, coins=int(self.coins), reward=int(reward),
                           kills=self.kills, spawned=self.spawned, ratio=ratio, stars=stars,
                           dmg_frac=dmg_frac, ground=self.ground_kills, combo=self.max_combo,
                           mission=self.m["id"], time=self.t)

    # ---------- отрисовка ----------
    def draw(self, s):
        t = self.terrain
        top = t.length - int(self.scroll) - H
        s.blit(t.surface, (0, 0), (0, max(0, top), FIELD_W, H))
        for img, y, x in self.decals:
            s.blit(img, (int(x - img.get_width() / 2), int(y - img.get_height() / 2)))
        for wr in self.wrecks:
            wr.draw(s)
        for f in self.fx_ground:
            f.draw(s)
        for g in self.ground:
            if g.y > -60:
                g.draw(s)
        if self.boss is not None and self.boss.ground:
            self.boss.draw(s)
        for b in self.bombs:
            b.draw(s)
        # тени облаков
        for c in self.clouds:
            sh = assets.cloud_shadows[c[2]]
            s.blit(sh, (int(c[0] + 26), int(c[1] + 34)))
        off = (10, 16)
        for e in self.enemies:
            e.draw_shadow(s, off)
        if self.boss is not None and not self.boss.ground:
            self.boss.draw_shadow(s, off)
        self.player.draw_shadow(s, off)
        if self.wingman:
            self.wingman.draw_shadow(s, off)
        for c in self.clouds:
            if not c[4]:
                s.blit(assets.clouds[c[2]], (int(c[0]), int(c[1])))
        for pk in self.pickups:
            pk.draw(s)
        for e in self.enemies:
            e.draw(s)
        if self.boss is not None and not self.boss.ground:
            self.boss.draw(s)
        for b in self.pbullets:
            b.draw(s)
        if self.wingman:
            self.wingman.draw(s)
        self.player.draw(s)
        for b in self.ebullets:
            spr = b.sprite()
            s.blit(spr, (int(b.x - spr.get_width() / 2), int(b.y - spr.get_height() / 2)))
        for f in self.fx_air:
            f.draw(s)
        # самолёты авиаудара
        for x, y in self.strike_planes:
            spr = assets.player["mosquito"].get(0, int(self.t * 30))
            big = pygame.transform.scale(spr, (spr.get_width() * 2, spr.get_height() * 2))
            s.blit(assets.player["mosquito"].shadow, (int(x - 10 + 30), int(y + 40)))
            s.blit(big, (int(x - big.get_width() / 2), int(y - big.get_height() / 2)))
        for c in self.clouds:
            if c[4]:
                s.blit(assets.clouds_high[c[2]], (int(c[0]), int(c[1])))
        # предупреждения
        for x, tl in self.warn_x:
            if int(tl * 8) % 2:
                font.BIG.draw(s, "!", x, H - 26, (255, 80, 60), align="center")
                font.FONT.draw(s, "РАКЕТОПЛАН", x, H - 10, (255, 120, 90), align="center")
        if self.lo.has("radar"):
            for e in self.enemies:
                if e.y < -4 and e.y > -120:
                    a = int(self.t * 6) % 2
                    col = (120, 255, 140) if a else (60, 180, 80)
                    x = max(6, min(FIELD_W - 6, int(e.x)))
                    pygame.draw.polygon(s, col, [(x - 3, 3), (x + 3, 3), (x, 8)])
        for tx in self.texts:
            tx.draw(s)
        if self.flash_white > 0:
            ov = pygame.Surface((FIELD_W, H))
            ov.fill((255, 255, 240))
            ov.set_alpha(int(200 * self.flash_white / 0.15))
            s.blit(ov, (0, 0))
        # полоса здоровья босса
        if self.boss is not None and self.boss.y > -60:
            b = self.boss
            from .. import ui
            ui.bar(s, 20, 8, FIELD_W - 40, 5, b.frac(), (220, 60, 50), segments=10)
            font.FONT.draw(s, b.name, FIELD_W // 2, 16, (255, 230, 200), align="center")
        # баннер
        if self.banner_t > 0:
            a, b = self.banner
            y = H // 2 - 40
            band = pygame.Surface((FIELD_W, 44), pygame.SRCALPHA)
            band.fill((0, 0, 0, 150))
            s.blit(band, (0, y - 6))
            col = (255, 80, 60) if a.startswith("ВНИМ") or a.startswith("САМ") else (255, 220, 90)
            if not a.startswith("ВНИМ") or int(self.banner_t * 4) % 2:
                font.BIG.draw(s, a, FIELD_W // 2, y, col, align="center")
            font.FONT.draw(s, b, FIELD_W // 2, y + 22, (230, 230, 220), align="center")
