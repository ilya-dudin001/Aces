"""Автоматические скриншоты для визуального контроля (без окна).

python tools/shots.py OUTDIR [scale]
Снимает: меню, ангар, карту, несколько боёв в разных театрах и с боссом.
"""
import os
import sys
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

OUT = "shots"
SCALE = 2


class FakeInp:
    def __init__(self):
        self.mouse = None
        self.click = self.rclick = self.mouse_held = self.mouse_moved = False
        self.wheel = 0
        self.joy = None
        self.t = 0.0

    def begin(self):
        pass

    def pressed(self, a):
        return False

    def held(self, a):
        return a == "fire"

    def axis(self):
        import math
        return math.sin(self.t * 0.9) * 0.8, math.sin(self.t * 0.37) * 0.3


def save(app, name):
    c = app.canvas
    img = pygame.transform.scale(c, (c.get_width() * SCALE, c.get_height() * SCALE))
    pygame.image.save(img, os.path.join(OUT, name + ".png"))
    print("saved", name)


def main():
    global OUT, SCALE
    OUT = sys.argv[1] if len(sys.argv) > 1 else "shots"
    SCALE = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    os.makedirs(OUT, exist_ok=True)
    from aces.app import App
    from aces import campaign_data as C
    app = App()
    app.loading()
    from aces.scenes.menu import MainMenu
    from aces.scenes import hangar, campaign, battle
    scenes = [("menu", lambda: MainMenu(app)),
              ("hangar", lambda: hangar.HangarScene(app)),
              ("chapters", lambda: campaign.ChapterSelectScene(app))]
    for name, f in scenes:
        try:
            sc = f()
            sc.enter()
            for _ in range(40):
                sc.t += 1 / 60
                sc.update(1 / 60, FakeInp())
            sc.draw(app.canvas)
            save(app, name)
        except Exception as e:
            import traceback
            traceback.print_exc()
    want = sys.argv[3].split(",") if len(sys.argv) > 3 else ["1-1", "2-1", "2-3", "1-5", "3-1"]
    byid = {m["id"]: m for m in C.MISSIONS}
    for mid in want:
        m = byid.get(mid)
        if not m:
            continue
        random.seed(1)
        sc = battle.BattleScene(app, m)
        inp = FakeInp()
        w = sc.world
        times = (6, 14, 24)
        t = 0.0
        k = 0
        if m.get("boss"):
            w.player.hp = 1e9
            w.player.lo.max_hp = 1e9
        while k < len(times):
            dt = 1 / 60
            t += dt
            inp.t = t
            w.player.hp = max(w.player.hp, w.player.lo.max_hp * 0.6)
            sc.update(dt, inp)
            if t >= times[k]:
                sc.draw(app.canvas)
                save(app, f"battle_{mid}_{k}")
                k += 1
        if m.get("boss"):
            w.t = w.duration
            w.state, w.state_t = "warn", 0.0
            from aces.game.bosses import Boss
            for _ in range(60 * 14):
                t += 1 / 60
                inp.t = t
                w.player.hp = max(w.player.hp, w.player.lo.max_hp * 0.6)
                sc.update(1 / 60, inp)
                if w.boss is not None and w.state == "boss" and w.state_t > 6:
                    break
            sc.draw(app.canvas)
            save(app, f"battle_{mid}_boss")
    pygame.quit()


if __name__ == "__main__":
    main()
