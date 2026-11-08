"""Расчёт итоговых характеристик самолёта с учётом улучшений и модулей."""
from .. import data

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
        L = lambda t: save.level(pid, t)
        self.lv = {t["id"]: L(t["id"]) for t in data.TRACKS}
        self.mods = set(save.equipped(pid))
        self.max_hp = p["hp"] * (1 + ARM[self.lv["armor"]])
        self.speed = p["speed"] * (1 + ENG[self.lv["engine"]])
        self.dmg = p["dmg"] * (1 + DMG[self.lv["dmg"]])
        self.rof = p["rof"] * (1 + ROF[self.lv["rof"]])
        self.streams = 2 + self.lv["pattern"]
        self.gun = p["gun"]
        self.special = p["special"]
        self.special_lv = self.lv["special"]
        self.strikes = p["strikes"] + STRIKES[self.lv["strike"]]
        self.strike_dmg = STRIKE_DMG[self.lv["strike"]]
        self.crit = CRIT[self.lv["aim"]]
        self.crit_mult = 2.0
        self.bullet_speed = 1 + BSPD[self.lv["aim"]]
        self.hitbox = p["hitbox"]
        self.dmg_taken = 1.0
        self.repair_mult = 1.0
        self.air_mult = 1.0
        self.ground_mult = 1.0
        self.boss_mult = 1.0
        self.armor_mult = 1.0
        self.bomb_mult = 1.0
        self.pierce = False
        self.wingman = False
        self.coin_mult = 1.0
        self.reward_mult = 1.0
        self.drop_mult = 1.0
        self.invuln = 1.2
        self.enemy_bullet_mult = 1.0
        # Особенности самолёта
        pid = self.id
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
            self.wingman = True
        elif pid == "mosquito":
            self.strikes += 1
            self.strike_dmg *= 1.5
        elif pid == "tempest":
            self.crit += 0.10
            self.crit_mult = 3.0
        elif pid == "meteor":
            self.bullet_speed *= 1.5
        # Модули
        m = self.mods
        if "ap" in m:
            self.armor_mult += 0.4
        if "ace" in m:
            self.boss_mult += 0.3
        if "glass" in m:
            self.dmg_taken *= 0.85
        if "medkit" in m:
            self.repair_mult *= 2
        if "flaps" in m:
            self.hitbox *= 0.75
            self.invuln += 0.6
        if "radar" in m:
            self.enemy_bullet_mult = 0.9
        if "bombbay" in m:
            self.strikes += 1
        if "wingman" in m:
            self.wingman = True
        if "trophy" in m:
            self.coin_mult += 0.25
        if "press" in m:
            self.reward_mult += 0.5
        if "lucky" in m:
            self.drop_mult += 0.35

    def has(self, mod):
        return mod in self.mods
