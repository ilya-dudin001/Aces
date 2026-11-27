"""Регрессионный прогон всех миссий без окна: python tools/smoke_test.py

Каждая миссия симулируется ~40 с (с отрисовкой каждого 3-го кадра), затем
принудительно запускается финал/босс. Падение = ненулевой код возврата.
"""
import os
import sys
import random
import traceback

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shots import FakeInp  # noqa: E402


def main():
    from aces.app import App
    from aces import campaign_data as C
    from aces.scenes import battle
    app = App()
    app.loading()
    bad = 0
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    for m in C.MISSIONS:
        if only and m["id"] not in only:
            continue
        try:
            random.seed(5)
            sc = battle.BattleScene(app, m)
            w = sc.world
            inp = FakeInp()
            t = 0.0
            for i in range(60 * 40):
                t += 1 / 60
                inp.t = t
                w.player.hp = max(w.player.hp, w.player.lo.max_hp * 0.5)
                sc.update(1 / 60, inp)
                if i % 3 == 0:
                    sc.draw(app.canvas)
            if m.get("boss"):
                w.state, w.state_t = "warn", 0.0
            else:
                w.state, w.state_t = "wrap", 0.0
            for i in range(60 * (22 if m.get("boss") else 8)):
                t += 1 / 60
                inp.t = t
                w.player.hp = max(w.player.hp, w.player.lo.max_hp * 0.5)
                if w.boss is not None and w.state == "boss" and i % 20 == 0:
                    w.boss.damage(w.boss.max_hp * 0.1)
                sc.update(1 / 60, inp)
                if i % 3 == 0:
                    sc.draw(app.canvas)
            extra = f" boss_killed={w.boss_killed}" if m.get("boss") else ""
            print(f"OK   {m['id']:5} kills={w.kills:3} fx={len(w.fx_air):3} state={w.state}{extra}")
        except Exception:
            bad += 1
            print(f"FAIL {m['id']}")
            traceback.print_exc()
    print("FAILED:", bad)
    sys.exit(1 if bad else 0)


main()
