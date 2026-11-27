"""Игровой мир миссии: прокрутка, спавн, цели, погода, столкновения, состояния."""
import math
import random
import zlib
import pygame

from .. import assets, audio, data, font
from ..config import FIELD_W, H
from ..gfx import terrain as TR
from .entities import Effect, Text, Pickup, GroundUnit, Wreck, prewarm
from .player import Player, Wingman
from .bosses import Boss
from .weather import Weather
from . import levelgen, missions
from . import vfx

ARMOR_THEATER = {"channel": "grey", "normandy": "green", "desert": "desert", "steppe": "green",
                 "winter": "winter", "fjord": "grey", "industrial": "grey", "city": "grey"}


class World:
    def __init__(self, mission, loadout, difficulty=1, seed=None):
        self.m = mission
        self.lo = loadout
        self.level = mission.get("level", 0)
        mi = self.level * 7 / 26
        self.diff = dict(data.DIFFICULTY[difficulty])
        self.diff["fire"] *= 1 + 0.07 * mi
        self.diff["dmg"] *= 1 + 0.10 * mi
        self.diff["bullet"] *= 1 + 0.03 * mi
        self.hp_scale = 2.5 * 1.22 ** mi
        self.coin_scale = 1 + 0.25 * mi
        self.bullet_speed = self.diff["bullet"] * loadout.enemy_bullet_mult
        self.tod = mission.get("time", "day")
        self.theater = "night" if self.tod == "night" else mission.get("theater")
        self.armor_theater = ARMOR_THEATER.get(mission["theme"], "grey")
        seed = seed if seed is not None else (zlib.crc32(mission["id"].encode()) & 0xFFFF) * 7919 + 13
        self.rnd = random.Random(seed)
        random.seed(seed)
        self.duration = mission["duration"]
        self.base_scroll = levelgen.SCROLL
        length = int(self.duration * levelgen.SCROLL) + H + 2600
        self.terrain = TR.generate(mission["theme"], length, FIELD_W, seed=seed)
        Weather.apply_terrain(self.terrain.surface, self.tod)
        self.scroll = 0.0
        self.scroll_v = levelgen.SCROLL
        self.t = 0.0
        self.weather = None
        self.player = Player(self, loadout)
        self.weather = Weather(self, mission.get("weather", "clear"), self.tod)
        mates = ["spitfire", "hurricane", "yak3", "p51"]
        mates = [p for p in mates if p != loadout.id]
        self.wingmen = [Wingman(self, mates[i], -1 if i == 0 else 1, loadout.wing_mult)
                        for i in range(min(2, loadout.wingmen))]
        self.enemies, self.ground, self.wrecks, self.decals = [], [], [], []
        self.pbullets, self.ebullets, self.bombs, self.pickups = [], [], [], []
        self.fx_air, self.fx_ground, self.texts, self.timers, self.fires = [], [], [], [], []
        self.groups = {}
        self.warn_x = []
        self.extra_ground = []
        self.objective = missions.TYPES[mission["type"]](self, mission.get("goal", {}))
        self.objective.setup()
        kinds = {k for k, _ in mission["ground"]} | {k for _, k, _ in self.extra_ground}
        if "loco" in kinds or "loco_train" in kinds:
            kinds |= {"loco", "boxcar", "flakcar"}
        kinds.discard("loco_train")
        prewarm(kinds, self.armor_theater)
        for eid, _ in mission["air"]:
            assets.enemy(eid, self.theater)
        if mission.get("boss"):
            Boss(self, mission["boss"])
        density_scale = 0.7 if mission["type"] in ("intercept", "defense") else 1.0
        self.waves = levelgen.air_waves(mission, self.rnd, density_scale)
        self.gspawns = levelgen.ground_spawns(mission, self.terrain, self.rnd)
        for wy, kind, p in self.extra_ground:
            if kind == "loco_train":
                self.gspawns.extend(levelgen.train(self.terrain, wy, self.rnd, hunt=True))
            else:
                self.gspawns.append((wy, kind, p))
        self.gspawns.sort(key=lambda e: e[0])
        self.wave_i = 0
        self.g_i = 0
        self.boss = None
        self.state = "intro"
        self.state_t = 0.0
        self.score = 0
        self.coins = 0
        self.kills = 0
        self.air_kills = 0
        self.spawned = 0
        self.ground_kills = 0
        self.crates = 0
        self.combo = 0
        self.combo_t = 0.0
        self.max_combo = 0
        self.shake_amt = 0.0
        self.strike_planes = []
        self.supply_t = loadout.supply or 0
        self.banner = (missions.TYPES[mission["type"]].name.upper() + ": " + mission["name"].upper(),
                       data_weather(mission))
        self.banner_t = 3.2
        self.result = None
        self.stats = {}
        self.boss_killed = False
        self.clouds = []
        ncl = {"cloudy": 9, "storm": 8, "rain": 6, "sand": 0, "fog": 3}.get(mission.get("weather"), 5)
        self.max_clouds = ncl
        for i in range(ncl):
            self._new_cloud(self.rnd.uniform(-60, H))
        self.flash_white = 0.0

    # ---------- утилиты ----------
    def sy(self, wy):
        return H - (wy - self.scroll)

    def later(self, delay, fn):
        self.timers.append([delay, fn])

    def shake(self, amt):
        self.shake_amt = max(self.shake_amt, amt)

    def stat(self, k, v=1):
        self.stats[k] = self.stats.get(k, 0) + v

    def fire_mult(self):
        return self.diff["fire"] * self.lo.efire_mult * (self.weather.fire_mult() if self.weather else 1.0)

    def popup(self, txt, x, y, col=(255, 230, 120), big=False):
        self.texts.append(Text(txt, x, y, col, big))

    def explode(self, x, y, size="small", sound=True, ground=False, fuel=False):
        vfx.explode(self, x, y, size, ground=ground, fuel=fuel)
        if sound:
            audio.play({"tiny": "small_boom", "small": "boom", "mid": "boom", "big": "big_boom",
                        "huge": "big_boom"}[size])
        if size in ("mid", "big", "huge"):
            self.shake({"mid": 3, "big": 7, "huge": 10}[size])

    def clear_bullets(self):
        for b in self.ebullets:
            self.fx_air.append(vfx.Flash(assets.vfx["hit"], b.x, b.y, 0.12))
        self.ebullets.clear()

    def _new_cloud(self, y=None):
        if not assets.clouds:
            return
        i = self.rnd.randrange(len(assets.clouds))
        high = self.rnd.random() < 0.3
        self.clouds.append([self.rnd.uniform(-40, FIELD_W - 30), y if y is not None else -80, i,
                            self.rnd.uniform(1.3, 1.9) if not high else 2.6, high])

    def _spawn_ground(self, wy, kind, p):
        follow = None
        if p.get("follow") == "road":
            follow = self.terrain.road_x
        elif p.get("follow") == "rail":
            follow = self.terrain.rail_x
        static = kind in ("radar", "fuel", "factory", "hangar", "flak", "bunker")
        u = GroundUnit(self, kind, p["x"], wy, angle=p.get("angle", 0 if static else 180), speed=p.get("speed", 0),
                       follow=follow, theater=self.armor_theater)
        self.ground.append(u)
        self.spawned += 1
        if p.get("hunt") and hasattr(self.objective, "register"):
            self.objective.register(u)
        elif isinstance(self.objective, missions.Hunt) and kind == self.objective.kind:
            self.objective.register(u)

    # ---------- основной цикл ----------
    def update(self, dt, inp, autofire=True):
        self.t += dt
        self.state_t += dt
        st = self.state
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
        for tm in self.timers[:]:
            tm[0] -= dt
            if tm[0] <= 0:
                self.timers.remove(tm)
                tm[1]()
        # --- состояния ---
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
                self.state, self.state_t = ("warn" if self.m.get("boss") else "wrap"), 0.0
        elif st == "wrap":
            if (not self.enemies and self.state_t > 2.0) or self.state_t > 7.0:
                self._end_mission()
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
        if self.objective.failed and st not in ("dead", "clear"):
            self.state, self.state_t = "dead", 0.0
            self.banner = ("ЗАДАНИЕ ПРОВАЛЕНО", self.objective.fail_reason)
            self.banner_t = 4.0
            audio.music(None)
            audio.play("fail")
        # --- наземные цели ---
        while self.g_i < len(self.gspawns) and self.gspawns[self.g_i][0] <= self.scroll + H + 60:
            wy, kind, p = self.gspawns[self.g_i]
            self.g_i += 1
            if st in ("intro", "play", "wrap"):
                self._spawn_ground(wy, kind, p)
        # --- снабжение ---
        if self.lo.supply and st in ("play", "boss"):
            self.supply_t -= dt
            if self.supply_t <= 0:
                self.supply_t = self.lo.supply
                k = random.choice(("power", "repair", "strike", "medal"))
                p = Pickup(k, random.uniform(40, FIELD_W - 40), -10)
                p.vy = 40
                self.pickups.append(p)
                self.popup("СБРОС СНАБЖЕНИЯ", FIELD_W / 2, 40, (140, 220, 140))
        # --- обновление объектов ---
        self.weather.update(dt)
        self.objective.update(dt)
        self.player.update(dt, inp, autofire)
        for wm in self.wingmen:
            wm.update(dt, autofire or inp.held("fire"))
        for e in self.enemies:
            e.update(dt)
        for g in self.ground:
            g.update(dt)
        if self.boss:
            self.boss.update(dt)
        for b in self.pbullets:
            b.update(dt, self)
        wind = self.weather.wind * 0.25
        for b in self.ebullets:
            b.update(dt)
            if wind:
                b.x += wind * dt
            if b.y < -20 or b.y > H + 20 or b.x < -20 or b.x > FIELD_W + 20:
                b.dead = True
        for b in self.bombs:
            b.update(dt, self)
        for f in self.fires:
            f.update(dt)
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
        if len(self.clouds) < self.max_clouds and self.rnd.random() < dt * 0.4:
            self._new_cloud()
        if self.combo_t > 0:
            self.combo_t -= dt
            if self.combo_t <= 0:
                self.combo = 0
        if self.shake_amt > 0:
            self.shake_amt = max(0, self.shake_amt - dt * 18)
        for sp in self.strike_planes:
            sp[1] -= 260 * dt
        self.strike_planes = [s for s in self.strike_planes if s[1] > -80]
        if self.flash_white > 0:
            self.flash_white -= dt
        self.collide()
        for e in self.enemies:
            if e.dead and e.escaped:
                self.objective.on_escape(e)
        self.enemies = [e for e in self.enemies if not e.dead]
        self.ground = [g for g in self.ground if not g.dead]
        self.wrecks = [w for w in self.wrecks if not w.dead]
        self.pbullets = [b for b in self.pbullets if not b.dead]
        self.ebullets = [b for b in self.ebullets if not b.dead]
        self.bombs = [b for b in self.bombs if not b.dead]
        self.fires = [f for f in self.fires if not f.dead]
        self.pickups = [p for p in self.pickups if not p.dead]
        self.fx_air = [f for f in self.fx_air if not f.dead]
        self.fx_ground = [f for f in self.fx_ground if not f.dead]
        self.texts = [t for t in self.texts if not t.dead]
        self.decals = [d for d in self.decals if d[1] < H + 30]
        if len(self.fx_air) > 500:
            self.fx_air = self.fx_air[-500:]

    def _end_mission(self):
        if self.state in ("clear", "dead"):
            return
        if self.objective.success():
            self.state, self.state_t = "clear", 0.0
            self.banner = ("ЗАДАНИЕ ВЫПОЛНЕНО", "Возвращаемся на базу")
            self.banner_t = 4.0
            audio.music(None)
            audio.play("victory")
        else:
            self.state, self.state_t = "dead", 0.0
            self.banner = ("ЗАДАНИЕ ПРОВАЛЕНО", "Цель миссии не достигнута")
            self.banner_t = 4.0
            audio.music(None)
            audio.play("fail")

    # ---------- столкновения и урон ----------
    def _mult(self, target, b):
        lo = self.lo
        m = lo.air_mult if target.is_air else lo.ground_mult
        if getattr(target, "armored", False):
            m *= lo.armor_mult
        if getattr(target, "heavy", False) or isinstance(target, Boss):
            m *= lo.big_mult
        if isinstance(target, Boss):
            m *= lo.boss_mult
        if self.tod == "night":
            m *= lo.night_mult
        return m

    def _apply(self, target, b, dmg):
        if self.lo.burn and not isinstance(target, Boss):
            target.burn = 3.0
            target.burn_dps = max(target.burn_dps, b.dmg * self.lo.burn)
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
        allies = self.objective.enemy_targets()
        if allies:
            for b in self.ebullets:
                for a in allies:
                    if (b.x - a.x) ** 2 + (b.y - a.y) ** 2 < (a.r + b.r) ** 2:
                        a.damage(b.dmg)
                        b.dead = True
                        break
        if not p.alive or p.intro:
            return
        hr = p.hitr
        for b in self.ebullets:
            if b.dead:
                continue
            rr = b.r + hr
            if (b.x - p.x) ** 2 + (b.y - p.y) ** 2 < rr * rr:
                if p.rolling:
                    continue
                if p.hit(b.dmg):
                    b.dead = True
                    vfx.hit(self, b.x, b.y)
                    vfx.explode(self, p.x + random.uniform(-4, 4), p.y + random.uniform(-4, 4), "tiny")
                    break
                b.dead = True
        for e in self.enemies:
            rr = e.r * 0.6 + hr
            if not e.dead and (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < rr * rr:
                if p.hit(18 * self.diff["dmg"]):
                    e.damage(40)
        if boss is not None and not boss.ground and boss.dying <= 0:
            if boss.hit_test(p.x, p.y, hr) is boss:
                p.hit(20 * self.diff["dmg"])
        mr = 14
        for pk in self.pickups:
            if (pk.x - p.x) ** 2 + (pk.y - p.y) ** 2 < mr * mr:
                pk.dead = True
                self.collect(pk)

    def _hit_fx(self, b, e):
        if random.random() < 0.6:
            vfx.hit(self, b.x, b.y - 2, armored=getattr(e, "armored", False))
        audio.play("hit_metal" if getattr(e, "armored", False) else "hit", 0.6)

    def ground_blast(self, x, y, radius, dmg):
        self.explode(x, y, "small" if radius > 14 else "tiny", sound=True, ground=True)
        self.decals.append([assets.g("crater", 7 if radius > 14 else 4, int(x) % 50), y, x])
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
        self.flash_white = 0.15
        for i in range(3):
            self.strike_planes.append([FIELD_W * (0.25 + i * 0.25), H + 40 + abs(i - 1) * 30])
        self.clear_bullets()
        dmg = self.lo.dmg * 12 * self.lo.strike_dmg + 40
        for i in range(10):
            def boom(i=i):
                self.explode(random.uniform(20, FIELD_W - 20), random.uniform(30, H - 40),
                             random.choice(("small", "mid")), sound=(i % 3 == 0), ground=True)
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
        self.combo = min(self.combo + 1, 999)
        self.combo_t = self.lo.combo_window
        self.max_combo = max(self.max_combo, self.combo)
        mult = 1 + min(self.combo, 30) // 6
        sc = e.d["score"] * mult
        self.score += sc
        big = getattr(e, "heavy", False)
        size = "mid" if big else "small"
        if not e.is_air:
            self.ground_kills += 1
            fuel = e.kind == "fuel"
            if fuel:
                size = "big"
                self.later(0.2, lambda: self.explode(e.x + 10, e.y - 6, "mid", ground=True, fuel=True))
                self.later(0.45, lambda: self.explode(e.x - 8, e.y + 4, "mid", ground=True, fuel=True,
                                                      sound=False))
            self.wrecks.append(Wreck(self, e))
            self.explode(e.x, e.y, size, ground=True, fuel=fuel)
            if getattr(e, "wake", False):
                vfx.water_burst(self, e.x, e.y, big)
        else:
            self.air_kills += 1
            vfx.air_kill(self, e, heavy=big)
            audio.play("boom" if not big else "big_boom")
            if big:
                self.shake(3)
        self.objective.on_kill(e)
        if mult > 1:
            self.popup(f"{sc}", e.x, e.y - 12, (255, 210, 90))
        val = e.d["coins"] * self.diff["coins"] * self.coin_scale
        n_gold = min(8, int(val // 10))
        rest = val - n_gold * 10
        for i in range(n_gold):
            self.pickups.append(Pickup("coin", e.x + random.uniform(-6, 6), e.y + random.uniform(-6, 6), 10))
        if rest >= 3 or n_gold == 0:
            self.pickups.append(Pickup("silver", e.x, e.y, max(3, int(rest))))
        dm = self.lo.drop_mult
        if random.random() < (0.25 if big else 0.05) * dm:
            k = random.choices(("power", "repair", "strike", "medal"), (4, 3, 1, 2))[0]
            if k == "power" and self.player.power >= self.lo.power_max:
                k = "medal"
            self.pickups.append(Pickup(k, e.x, e.y))
        if random.random() < (0.07 if big else 0.006) * dm:
            self.pickups.append(Pickup("crate", e.x, e.y))
        g = getattr(e, "group", None)
        if g is not None and g in self.groups:
            self.groups[g] -= 1
            if self.groups[g] <= 0:
                del self.groups[g]
                k = "power" if self.player.power < self.lo.power_max else "medal"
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
        self.boss_killed = True
        for _ in range(25):
            self.pickups.append(Pickup("coin", boss.x + random.uniform(-40, 40), boss.y + random.uniform(-30, 30),
                                       20 + self.level))
        self.pickups.append(Pickup("medal", boss.x, boss.y))
        self.crates += 1
        self.popup("+ТРОФЕЙНЫЙ ЯЩИК", boss.x, boss.y - 30, (240, 200, 120), big=True)
        self.boss = None
        if self.objective.success():
            self.state, self.state_t = "clear", 0.0
            self.banner = ("ЦЕЛЬ УНИЧТОЖЕНА", "Миссия выполнена!")
            self.banner_t = 4.0
            audio.music(None)
            audio.play("victory")
        else:
            self._end_mission()

    def player_dead(self):
        p = self.player
        self.explode(p.x, p.y, "big")
        img = p.sprite.get(0, 0)
        self.fx_air.append(vfx.FallingWreck(self, img, p.x, p.y, 0, 30, 2.0, heavy=True))
        self.banner = ("САМОЛЁТ СБИТ", "Миссия провалена")
        self.banner_t = 4.0
        audio.music(None)
        self.later(1.0, lambda: audio.play("fail"))

    def collect(self, pk):
        p = self.player
        k = pk.kind
        if k in ("coin", "silver"):
            self.coins += pk.value * self.lo.coin_mult
            self.score += int(pk.value * 5)
            audio.play("coin", 0.5)
        elif k == "power":
            if p.power < self.lo.power_max:
                p.power += 1
                self.popup("УСИЛЕНИЕ!", p.x, p.y - 20, (255, 120, 100))
            else:
                self.score += 2000
                self.popup("+2000", p.x, p.y - 20)
            audio.play("power")
        elif k == "repair":
            p.hp = min(p.lo.max_hp, p.hp + p.lo.max_hp * 0.25 * p.lo.repair_mult)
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
        elif k == "crate":
            self.crates += 1
            self.popup("ТРОФЕЙНЫЙ ЯЩИК!", p.x, p.y - 20, (240, 200, 120))
            audio.play("buy")

    def finish(self, victory):
        p = self.player
        if victory and self.m.get("boss") and not self.boss_killed:
            victory = False
        victory = victory and self.objective.success()
        dmg_frac = p.dmg_taken_total / max(1.0, p.lo.max_hp)
        ratio = self.kills / max(1, self.spawned + (1 if victory else 0))
        stars = 0
        bonus = False
        if victory:
            bonus = self.objective.bonus()
            stars = 1 + bonus + (dmg_frac <= 0.5)
        reward = self.m["reward"] * (0.6 + 0.2 * stars) * self.diff["coins"] if victory else 0
        st = dict(self.stats)
        st["air"] = self.air_kills
        st["ground"] = self.ground_kills
        st["kills"] = self.kills
        st["best_combo"] = self.max_combo
        if victory and p.dmg_taken_total <= 0.01:
            st["flawless"] = 1
        if victory and isinstance(self.objective, missions.Escort) and bonus:
            st["escort_full"] = 1
        if self.boss_killed:
            st["bosses"] = 1
        self.result = dict(victory=victory, score=self.score, coins=int(self.coins), reward=int(reward),
                           kills=self.kills, spawned=self.spawned, ratio=ratio, stars=stars, bonus=bonus,
                           dmg_frac=dmg_frac, ground=self.ground_kills, combo=self.max_combo,
                           mission=self.m["id"], time=self.t, crates=self.crates, stats=st)

    # ---------- отрисовка ----------
    def _draw_water(self, s, top):
        """Анимированные блики на гребнях волн, только там, где вода."""
        fr = assets.vfx["water_glint"]
        g = fr[int(self.t * 5) % len(fr)]
        T = g.get_width()
        ov = getattr(self, "_wov", None)
        if ov is None:
            ov = self._wov = pygame.Surface((FIELD_W, H))
        oy = -((top + int(self.t * 3)) % T)
        ox = -(int(self.t * 4) % T)
        for yy in range(oy, H, T):
            for xx in range(ox, FIELD_W, T):
                ov.blit(g, (xx, yy))
        ov.blit(self.terrain.water_mask, (0, 0), (0, top, FIELD_W, H), special_flags=pygame.BLEND_MULT)
        s.blit(ov, (0, 0), special_flags=pygame.BLEND_ADD)

    def draw(self, s):
        t = self.terrain
        top = t.length - int(self.scroll) - H
        s.blit(t.surface, (0, 0), (0, max(0, top), FIELD_W, H))
        if t.water_mask is not None:
            self._draw_water(s, max(0, top))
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
        self.objective.draw_ground(s)
        self.weather.draw_ground(s)
        for b in self.bombs:
            b.draw(s)
        for c in self.clouds:
            s.blit(assets.cloud_shadows[c[2]], (int(c[0] + 26), int(c[1] + 34)))
        off = (10, 16)
        for e in self.enemies:
            e.draw_shadow(s, off)
        if self.boss is not None and not self.boss.ground:
            self.boss.draw_shadow(s, off)
        self.player.draw_shadow(s, off)
        for wm in self.wingmen:
            wm.draw_shadow(s, off)
        for c in self.clouds:
            if not c[4]:
                s.blit(assets.clouds[c[2]], (int(c[0]), int(c[1])))
        for pk in self.pickups:
            pk.draw(s)
        for e in self.enemies:
            e.draw(s)
        if self.boss is not None and not self.boss.ground:
            self.boss.draw(s)
        self.objective.draw_air(s)
        self.weather.draw_fog(s)
        # Метки целей и полосы прочности
        for e in self.enemies + self.ground:
            if e.dead or not -20 < e.y < H + 10:
                continue
            if getattr(e, "target_mark", False):
                r = int(e.r + 5)
                col = (255, 220, 70) if int(self.t * 4) % 2 else (255, 160, 40)
                x, y = int(e.x), int(e.y)
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        s.fill(col, (x + sx * r - (3 if sx > 0 else 0), y + sy * r, 4, 1))
                        s.fill(col, (x + sx * r, y + sy * r - (3 if sy > 0 else 0), 1, 4))
            if self.lo.hpbars and e.hp < e.max_hp:
                w = int(e.r * 1.6)
                s.fill((0, 0, 0), (int(e.x - w / 2) - 1, int(e.y - e.r - 6) - 1, w + 2, 4))
                s.fill((220, 60, 50), (int(e.x - w / 2), int(e.y - e.r - 6), max(1, int(w * e.hp / e.max_hp)), 2))
        for b in self.pbullets:
            b.draw(s)
        for wm in self.wingmen:
            wm.draw(s)
        self.player.draw(s)
        for b in self.ebullets:
            spr = b.sprite()
            s.blit(spr, (int(b.x - spr.get_width() / 2), int(b.y - spr.get_height() / 2)))
        for f in self.fx_air:
            f.draw(s)
        for x, y in self.strike_planes:
            spr = assets.player["mosquito"].get(0, int(self.t * 30))
            big = pygame.transform.scale(spr, (spr.get_width() * 2, spr.get_height() * 2))
            s.blit(assets.player["mosquito"].shadow, (int(x + 20), int(y + 40)))
            s.blit(big, (int(x - big.get_width() / 2), int(y - big.get_height() / 2)))
        for c in self.clouds:
            if c[4]:
                s.blit(assets.clouds_high[c[2]], (int(c[0]), int(c[1])))
        self.weather.draw_top(s)
        for x, tl in self.warn_x:
            if int(tl * 8) % 2:
                font.BIG.draw(s, "!", x, H - 26, (255, 80, 60), align="center")
                font.FONT.draw(s, "РАКЕТОПЛАН", x, H - 10, (255, 120, 90), align="center")
        if self.lo.warn:
            for e in self.enemies:
                if -120 < e.y < -4:
                    col = (120, 255, 140) if int(self.t * 6) % 2 else (60, 180, 80)
                    x = max(6, min(FIELD_W - 6, int(e.x)))
                    pygame.draw.polygon(s, col, [(x - 3, 3), (x + 3, 3), (x, 8)])
        for tx in self.texts:
            tx.draw(s)
        if self.flash_white > 0:
            ov = pygame.Surface((FIELD_W, H))
            ov.fill((255, 255, 240))
            ov.set_alpha(int(200 * min(1, self.flash_white / 0.15)))
            s.blit(ov, (0, 0))
        if self.boss is not None and self.boss.y > -60:
            from .. import ui
            b = self.boss
            band = getattr(self, "_boss_band", None)
            if band is None:
                band = self._boss_band = pygame.Surface((FIELD_W - 24, 22), pygame.SRCALPHA)
                band.fill((14, 16, 20, 170))
                band.fill((255, 196, 72, 200), (0, 0, FIELD_W - 24, 1))
            s.blit(band, (12, 3))
            ui.lamp(s, 16, 8, int(self.t * 3) % 2, ui.RED, 7)
            ui.bar(s, 28, 8, FIELD_W - 46, 5, b.frac(), (226, 64, 52), segments=10)
            font.FONT.draw(s, b.name, FIELD_W // 2, 15, (255, 230, 200), align="center")
        if self.banner_t > 0:
            self._draw_banner(s)

    def _draw_banner(self, s):
        """Баннер событий: полоса выезжает к центру, янтарные кромки, шевроны."""
        a, b = self.banner
        bad = a.startswith(("ВНИМ", "САМ", "ЗАДАНИЕ ПРОВ"))
        col = (255, 84, 64) if bad else (255, 214, 90)
        edge = (200, 50, 40) if bad else (255, 196, 72)
        if getattr(self, "_banner_key", None) != self.banner:
            self._banner_key = self.banner
            self._banner_start = self.t
        age = self.t - self._banner_start
        k = min(1.0, age / 0.18)
        out = min(1.0, self.banner_t / 0.25)
        hh = int(46 * k * out)
        if hh < 2:
            return
        y0 = H // 2 - 46
        cy = y0 + 23
        band = getattr(self, "_banner_band", None)
        if band is None:
            band = self._banner_band = pygame.Surface((FIELD_W, 46), pygame.SRCALPHA)
            band.fill((10, 12, 16, 175))
            for x in range(-46, FIELD_W, 12):
                pygame.draw.line(band, (255, 255, 255, 7), (x, 45), (x + 45, 0), 4)
        s.blit(band, (0, cy - hh // 2), (0, 23 - hh // 2, FIELD_W, hh))
        s.fill(edge, (0, cy - hh // 2, FIELD_W, 1))
        s.fill(edge, (0, cy + hh // 2 - 1, FIELD_W, 1))
        if k < 1 or out < 1:
            return
        for i in range(3):
            xo = 6 + i * 5
            for sx in (xo, FIELD_W - xo - 3):
                d = 1 if sx < FIELD_W // 2 else -1
                pygame.draw.polygon(s, edge, [(sx + (0 if d > 0 else 3), cy - 4), (sx + (3 if d > 0 else 0), cy),
                                              (sx + (0 if d > 0 else 3), cy + 4)])
        if not a.startswith("ВНИМ") or int(self.banner_t * 4) % 2:
            f = font.BIG if font.BIG.size(a)[0] < FIELD_W - 40 else font.FONT
            f.draw(s, a, FIELD_W // 2, cy - 15, col, shadow=(30, 14, 8), align="center")
        font.FONT.draw(s, b, FIELD_W // 2, cy + 7, (232, 232, 222), align="center")


def data_weather(m):
    from ..campaign_data import WEATHER, TIMES
    return f"{TIMES[m.get('time', 'day')]} · {WEATHER[m.get('weather', 'clear')]}"
