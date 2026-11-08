"""Итоговые характеристики самолёта: базовые данные + улучшения + оснащение + перки пилота."""
from .. import data, parts_data, pilot_data

DMG = [0, 0.15, 0.30, 0.45, 0.65, 0.85, 1.10]
ROF = [0, 0.10, 0.20, 0.30, 0.42, 0.55, 0.70]
ARM = [0, 0.15, 0.30, 0.45, 0.65, 0.85, 1.10]
ENG = [0, 0.06, 0.12, 0.18, 0.25, 0.32]
CRIT = [0.03, 0.07, 0.11, 0.15, 0.19, 0.25]
BSPD = [0, 0, 0, 0.10, 0.15, 0.25]
STRIKES = [0, 1, 1, 2, 2]
STRIKE_DMG = [1.0, 1.0, 1.25, 1.25, 1.6]


class Loadout:
    def __init__(self, save, plane_id=None):
        pid = plane_id or save.d["selected"]
        p = data.PLANE_BY_ID[pid]
        self.plane = p
        self.id = pid
        self.skin = save.skin_of(pid)
        self.lv = {t["id"]: save.level(pid, t["id"]) for t in data.TRACKS}
        # --- сбор модификаторов из оснащения и перков ---
        self.equip = save.equipment(pid)
        m = {}
        self.heavy = None
        self.heavy_pow = 1.0
        for cat, part_id in self.equip.items():
            part = parts_data.PART_BY_ID[part_id]
            st = parts_data.part_stats(part, save.part_level(part_id))
            for k, v in st.items():
                if k == "supply" and "supply" in m:
                    m[k] = min(m[k], v)
                else:
                    m[k] = m.get(k, 0) + v
            if part["heavy"]:
                self.heavy = part["heavy"]
        self.perks = {k: v for k, v in save.d["pilot"]["perks"].items() if v > 0}
        for k, v in pilot_data.perk_stats(self.perks).items():
            if k == "supply" and "supply" in m:
                m[k] = min(m[k], v)
            else:
                m[k] = m.get(k, 0) + v
        self.mods = m
        g = lambda k, d=0: m.get(k, d)
        if self.heavy:
            self.heavy_pow = 1 + g("heavy_pow") / 100
        lv = self.lv
        self.max_hp = p["hp"] * (1 + ARM[lv["armor"]]) * (1 + g("hp_pct") / 100)
        self.speed = p["speed"] * (1 + ENG[lv["engine"]]) * (1 + g("speed_pct") / 100)
        self.accel = self.speed * 5.0 * p.get("agility", 1.0) * (1 + g("accel_pct") / 100)
        self.dmg = p["dmg"] * (1 + DMG[lv["dmg"]]) * (1 + g("dmg_pct") / 100)
        self.rof = p["rof"] * (1 + ROF[lv["rof"]]) * (1 + g("rof_pct") / 100)
        self.streams = 2 + lv["pattern"]
        self.gun = p["gun"]
        self.special = p["special"]
        self.special_lv = lv["special"]
        self.strikes = p["strikes"] + STRIKES[lv["strike"]] + int(g("strikes"))
        self.strike_dmg = STRIKE_DMG[lv["strike"]] * (1 + g("strike_pct") / 100)
        self.crit = CRIT[lv["aim"]] + g("crit") / 100
        self.crit_mult = 2.0
        self.bullet_speed = (1 + BSPD[lv["aim"]]) * (1 + g("bullet_speed_pct") / 100)
        self.hitbox = p["hitbox"] * max(0.4, 1 + g("hitbox_pct") / 100)
        self.dmg_taken = max(0.3, 1 + g("taken_pct") / 100)
        self.repair_mult = 1 + g("repair_pct") / 100
        self.air_mult = 1.0
        self.ground_mult = 1.0
        self.boss_mult = 1 + g("boss_pct") / 100
        self.big_mult = 1 + g("big_pct") / 100
        self.armor_mult = 1 + g("armor_pct") / 100
        self.bomb_mult = 1.0
        self.pierce = False
        self.pierce_chance = g("pierce") / 100
        self.burn = g("burn_pct") / 100
        self.explosive = g("explosive") / 100
        self.homing = g("homing")
        self.hpbars = g("hpbars") > 0
        self.warn = g("warn") > 0
        self.vision = g("vision") > 0
        self.first_delay = g("first_delay")
        self.beam_resist = min(1.0, g("beam_resist") / 100)
        self.aim_noise = g("aim_noise")
        self.efire_mult = max(0.5, 1 + g("efire_pct") / 100)
        self.jam = g("jam") / 100
        self.night_mult = 1 + g("night_pct") / 100
        self.wep_cap = 2.5 * (1 + g("wep_cap") / 100)
        self.wep_speed = 1.4 * (1 + g("wep_speed") / 100)
        self.wep_regen = (1 / 7.0) * (1 + g("wep_regen") / 100)
        self.wep_repair = g("wep_repair") > 0
        self.extinguish = g("extinguish") / 100
        self.roll_cd = 6.0 * max(0.35, 1 + g("roll_cd") / 100)
        self.dodge = min(0.4, g("dodge") / 100)
        self.regen = g("regen") / 100
        self.revive = g("revive") / 100
        self.magnet = 26 + g("magnet")
        self.supply = max(20, g("supply") - g("supply_cut")) if g("supply") else None
        self.combo_window = 1.6 + g("combo_window")
        self.power_start = int(g("power_start"))
        self.power_max = 2 + int(g("power_max"))
        self.shield = int(g("shield"))
        self.shield_cd = 55 + g("shield_cd")
        self.wingmen = int(g("wingman"))
        self.wing_mult = 1 + g("wing_pct") / 100
        self.coin_mult = 1 + g("coin_pct") / 100
        self.reward_mult = 1.0
        self.drop_mult = 1 + g("drop_pct") / 100
        self.invuln = 1.2 + g("invuln")
        self.enemy_bullet_mult = 1 + g("ebullet_pct") / 100
        # --- особенности самолётов ---
        if pid == "hurricane":
            self.repair_mult += 0.25
        elif pid == "p40":
            self.bomb_mult = 1.3
        elif pid == "yak3":
            self.hitbox *= 0.7
        elif pid == "spitfire":
            self.air_mult += 0.2
        elif pid == "il2":
            self.dmg_taken *= 0.75
        elif pid == "p47":
            self.ground_mult += 0.25
        elif pid == "la7":
            self.pierce = True
        elif pid == "p51":
            self.wingmen = max(self.wingmen, 1)
        elif pid == "mosquito":
            self.strikes += 1
            self.strike_dmg *= 1.5
        elif pid == "tempest":
            self.crit += 0.10
            self.crit_mult = 3.0
        elif pid == "meteor":
            self.bullet_speed *= 1.5
