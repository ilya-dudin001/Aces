"""Сохранение прогресса (JSON в каталоге пользователя)."""
import json
import os

from .config import save_dir

VERSION = 3

DEFAULT = {
    "version": VERSION,
    "coins": 1200,
    "planes": ["hurricane"],
    "selected": "hurricane",
    "plane_xp": {},
    "free_xp": 0,
    "research": {},
    "bought": {},
    "researched_planes": ["hurricane"],
    "parts": {"w_std": 1, "f_b78": 1, "e_overhaul": 1, "a_back": 1},
    "equip": {},
    "skins": [],
    "skin_sel": {},
    "pilot": {"xp": 0, "perks": {}},
    "ach": [],
    "missions": {},
    "stats": {"kills": 0, "air": 0, "flights": 0, "coins_total": 0, "ground": 0, "bosses": 0, "photos": 0,
              "v1": 0, "escort_full": 0, "flawless": 0, "best_combo": 0, "crates": 0},
    "settings": {"music": 0.5, "sfx": 0.7, "fullscreen": False, "autofire": True, "shake": True,
                 "difficulty": 1},
    "seen_chapter": 1,
}

# Цены модулей версии 1 — возвращаются монетами при переходе на оснащение
_V1_MODULE_PRICES = {"incendiary": 2500, "ap": 3000, "explosive": 5500, "tailgun": 4000, "rockets": 6000,
                     "wingman": 9000, "ace": 7000, "glass": 2000, "repair": 4500, "extinguisher": 3500,
                     "parachute": 8000, "medkit": 2500, "flaps": 5000, "radar": 3000, "wep": 4000,
                     "bombbay": 5000, "magnet": 2000, "sync": 6000, "trophy": 4000, "press": 5000,
                     "lucky": 6000, "supply": 7500}


class Save:
    def __init__(self, path=None):
        self.path = path or os.path.join(save_dir(), "save.json")
        self.d = json.loads(json.dumps(DEFAULT))
        self.migrated = False
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except (OSError, ValueError):
            return
        if loaded.get("version", 1) < 2:
            loaded = self._migrate_v1(loaded)
        if loaded.get("version", 1) < 3:
            loaded = self._migrate_v2(loaded)
        for k, v in loaded.items():
            if isinstance(v, dict) and isinstance(self.d.get(k), dict):
                self.d[k].update(v)
            else:
                self.d[k] = v

    def _migrate_v1(self, old):
        """v1 → v2: модули заменены оснащением (стоимость возвращается), кампания перестроена в главы."""
        self.migrated = "v2"
        refund = sum(_V1_MODULE_PRICES.get(m, 0) for m in old.get("modules", []))
        new = {k: old[k] for k in ("coins", "planes", "selected", "upgrades", "settings") if k in old}
        new["coins"] = new.get("coins", 0) + refund
        st = dict(old.get("stats", {}))
        st["air"] = st.get("kills", 0) - st.get("ground", 0)
        new["stats"] = st
        # опыт пилота за прежние успехи
        stars = sum(v.get("stars", 0) for v in old.get("missions", {}).values())
        new["pilot"] = {"xp": stars * 400, "perks": {}}
        new["version"] = 2
        return new

    def _migrate_v2(self, old):
        """v2 → v3: ветки улучшений заменены исследованием модулей.

        Модули, чьи уровни уже были куплены, выдаются изученными и купленными;
        остаток потраченных на ветки монет возвращается. Самолёты, открытые
        по числу миссий, считаются изученными."""
        from . import data, research_data as R
        self.migrated = "v3"
        new = dict(old)
        ups = new.pop("upgrades", {}) or {}
        planes = new.get("planes", ["hurricane"])
        research, bought, refund = {}, {}, 0
        for pid in planes:
            if pid not in data.PLANE_BY_ID:
                continue
            p = data.PLANE_BY_ID[pid]
            lv = ups.get(pid, {})
            for tr in data.TRACKS:
                for k in range(min(lv.get(tr["id"], 0), tr["max"])):
                    refund += data.track_cost(tr, p, k)
            got = []
            for slot in R.SLOTS:
                for step in range(1, R.steps(slot["id"])):
                    if all(lvls[step] <= lv.get(tid, 0) for tid, lvls in slot["lv"].items()):
                        got.append(R.mid(slot["id"], step))
            # перекрёстные требования (усиленное крыло под тяжёлое вооружение)
            # считаются изученными, чтобы купленное вооружение не пропало
            extra = [r for m in got for r in R.requirements(m) if r not in got]
            refund -= sum(R.module_price(pid, m) for m in got)
            research[pid] = got + sorted(set(extra))
            bought[pid] = list(got)
        done = sum(1 for v in new.get("missions", {}).values() if v.get("stars", 0) > 0)
        rp = [p["id"] for p in data.PLANES if p["id"] in planes or done >= p["unlock"]]
        new["research"], new["bought"], new["researched_planes"] = research, bought, rp
        new["coins"] = new.get("coins", 0) + max(0, refund)
        new["plane_xp"], new["free_xp"] = {}, 0
        new["version"] = VERSION
        return new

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

    # --- монеты ---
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

    # --- исследования: опыт, модули, самолёты ---
    def plane_xp(self, pid):
        return self.d["plane_xp"].get(pid, 0)

    @property
    def free_xp(self):
        return self.d["free_xp"]

    def add_plane_xp(self, pid, xp):
        """Начисляет опыт самолёту и долю в свободный опыт. Возвращает свободный опыт."""
        from .research_data import FREE_SHARE
        self.d["plane_xp"][pid] = self.plane_xp(pid) + int(xp)
        free = int(xp * FREE_SHARE)
        self.d["free_xp"] += free
        return free

    def can_pay_xp(self, pid, cost, use_free=False):
        have = self.plane_xp(pid) + (self.free_xp if use_free else 0)
        return have >= cost

    def pay_xp(self, pid, cost, use_free=False):
        """Списывает опыт самолёта, недостаток — из свободного (если разрешено)."""
        if not self.can_pay_xp(pid, cost, use_free):
            return False
        own = min(self.plane_xp(pid), cost)
        self.d["plane_xp"][pid] = self.plane_xp(pid) - own
        self.d["free_xp"] -= cost - own
        return True

    def researched(self, pid, module_id):
        return module_id.endswith("0") or module_id in self.d["research"].get(pid, [])

    def bought(self, pid, module_id):
        return module_id.endswith("0") or module_id in self.d["bought"].get(pid, [])

    def set_researched(self, pid, module_id):
        lst = self.d["research"].setdefault(pid, [])
        if module_id not in lst:
            lst.append(module_id)

    def set_bought(self, pid, module_id):
        lst = self.d["bought"].setdefault(pid, [])
        if module_id not in lst:
            lst.append(module_id)

    def installed(self, pid):
        """{слот: шаг} — на самолёте стоит лучший купленный модуль каждого слота."""
        from .research_data import SLOTS, steps, mid
        out = {}
        for s in SLOTS:
            out[s["id"]] = max(k for k in range(steps(s["id"])) if self.bought(pid, mid(s["id"], k)))
        return out

    def level(self, plane_id, track_id):
        from .research_data import track_levels
        return track_levels(self.installed(plane_id))[track_id]

    def plane_researched(self, pid):
        return pid in self.d["researched_planes"]

    def set_plane_researched(self, pid):
        if pid not in self.d["researched_planes"]:
            self.d["researched_planes"].append(pid)

    def elite(self, pid):
        """Все модули и все следующие самолёты изучены."""
        from .research_data import all_modules, children
        return (all(self.researched(pid, m) for m in all_modules())
                and all(self.plane_researched(c) for c, _ in children(pid)))

    def owns(self, plane_id):
        return plane_id in self.d["planes"]

    # --- оснащение ---
    def part_level(self, pid):
        return self.d["parts"].get(pid, 0)

    def owns_part(self, pid):
        return self.d["parts"].get(pid, 0) > 0

    def give_part(self, pid):
        """Возвращает 'new' | 'up' | 'max'."""
        from .parts_data import PART_BY_ID, max_level
        lv = self.part_level(pid)
        if lv == 0:
            self.d["parts"][pid] = 1
            return "new"
        if lv < max_level(PART_BY_ID[pid]):
            self.d["parts"][pid] = lv + 1
            return "up"
        return "max"

    def equipment(self, plane_id):
        """{категория: id детали} с подстановкой стартовых деталей."""
        from .parts_data import STARTER
        eq = dict(self.d["equip"].get(plane_id, {}))
        for cat, pid in STARTER.items():
            if cat not in eq:
                eq[cat] = pid
        return {c: p for c, p in eq.items() if p and self.owns_part(p)}

    def set_part(self, plane_id, cat, pid):
        self.d["equip"].setdefault(plane_id, {})[cat] = pid

    # --- окраски ---
    def skin_owned(self, pid, sid):
        return sid == "default" or f"{pid}:{sid}" in self.d["skins"]

    def give_skin(self, key):
        if key not in self.d["skins"]:
            self.d["skins"].append(key)

    def skin_of(self, pid):
        return self.d["skin_sel"].get(pid, "default")

    # --- пилот ---
    def pilot_level(self):
        from .pilot_data import level_from_xp
        return level_from_xp(self.d["pilot"]["xp"])[0]

    def perk_rank(self, pid):
        return self.d["pilot"]["perks"].get(pid, 0)

    def perk_points(self):
        spent = sum(self.d["pilot"]["perks"].values())
        return self.pilot_level() - 1 - spent

    def branch_points(self, branch):
        from .pilot_data import PERK_BY_ID
        return sum(r for p, r in self.d["pilot"]["perks"].items() if PERK_BY_ID[p]["branch"] == branch)

    # --- кампания ---
    def stars(self, mid):
        return self.d["missions"].get(str(mid), {}).get("stars", 0)

    def total_stars(self):
        return sum(v.get("stars", 0) for v in self.d["missions"].values())

    def missions_done(self):
        return sum(1 for v in self.d["missions"].values() if v.get("stars", 0) > 0)

    def record_mission(self, mid, stars, score):
        m = self.d["missions"].setdefault(str(mid), {"stars": 0, "score": 0})
        first = m["stars"] == 0 and stars > 0
        m["stars"] = max(m["stars"], stars)
        m["score"] = max(m["score"], score)
        return first
