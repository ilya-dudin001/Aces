"""Замер времени кадра (update+draw+вывод в окно) в бою: python tools/perf.py [миссии]"""
import os
import sys
import time
import random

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
    ids = sys.argv[1].split(",") if len(sys.argv) > 1 else ["1-1", "2-1", "5-5"]
    byid = {m["id"]: m for m in C.MISSIONS}
    for mid in ids:
        m = byid.get(mid)
        if not m:
            continue
        random.seed(2)
        sc = battle.BattleScene(app, m)
        inp = FakeInp()
        times = []
        t = 0
        for i in range(60 * 40):
            t += 1 / 60
            inp.t = t
            sc.world.player.hp = max(sc.world.player.hp, sc.world.player.lo.max_hp * 0.5)
            a = time.perf_counter()
            sc.update(1 / 60, inp)
            sc.draw(app.canvas)
            app.display.present(app.canvas)
            times.append((time.perf_counter() - a) * 1000)
        times.sort()
        n = len(times)
        print(f"{mid}: avg {sum(times) / n:.2f} ms  p95 {times[int(n * .95)]:.2f}  max {times[-1]:.2f}  "
              f"fx={len(sc.world.fx_air)}")


main()
