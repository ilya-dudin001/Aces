"""Сохранение прогресса (JSON в каталоге пользователя)."""
import json
import os

from .config import save_dir
from . import data

DEFAULT = {
    "version": 1,
    "coins": 1200,
    "planes": ["hurricane"],
    "selected": "hurricane",
    "upgrades": {},
    "modules": [],
    "equipped": {},
    "missions": {},
    "best_survival": 0,
    "stats": {"kills": 0, "flights": 0, "coins_total": 0, "ground": 0, "bosses": 0},
    "settings": {"music": 0.5, "sfx": 0.7, "fullscreen": False, "autofire": True, "shake": True,
                 "difficulty": 1, "scale": 2},
}


class Save:
    def __init__(self):
        self.path = os.path.join(save_dir(), "save.json")
        self.d = json.loads(json.dumps(DEFAULT))
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            for k, v in loaded.items():
                if isinstance(v, dict) and isinstance(self.d.get(k), dict):
                    self.d[k].update(v)
                else:
                    self.d[k] = v
        except (OSError, ValueError):
            pass

    def write(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError as e:
            print("Не удалось сохранить:", e)

    def reset(self):
        settings = dict(self.d["settings"])
        self.d = json.loads(json.dumps(DEFAULT))
        self.d["settings"] = settings
        self.write()

    # --- удобные методы ---
    @property
    def coins(self):
        return self.d["coins"]

    def add_coins(self, v):
        self.d["coins"] += int(v)
        if v > 0:
            self.d["stats"]["coins_total"] += int(v)

    def spend(self, v):
        if self.d["coins"] >= v:
            self.d["coins"] -= int(v)
            return True
        return False

    def level(self, plane_id, track_id):
        return self.d["upgrades"].get(plane_id, {}).get(track_id, 0)

    def set_level(self, plane_id, track_id, lvl):
        self.d["upgrades"].setdefault(plane_id, {})[track_id] = lvl

    def owns(self, plane_id):
        return plane_id in self.d["planes"]

    def equipped(self, plane_id):
        return list(self.d["equipped"].get(plane_id, []))

    def set_equipped(self, plane_id, mods):
        self.d["equipped"][plane_id] = list(mods)

    def max_mission_done(self):
        done = [int(k) for k, v in self.d["missions"].items() if v.get("stars", 0) > 0]
        return max(done) if done else 0

    def mission_unlocked(self, mid):
        return mid <= self.max_mission_done() + 1

    def stars(self, mid):
        return self.d["missions"].get(str(mid), {}).get("stars", 0)

    def total_stars(self):
        return sum(v.get("stars", 0) for v in self.d["missions"].values())

    def record_mission(self, mid, stars, score):
        m = self.d["missions"].setdefault(str(mid), {"stars": 0, "score": 0})
        m["stars"] = max(m["stars"], stars)
        m["score"] = max(m["score"], score)
