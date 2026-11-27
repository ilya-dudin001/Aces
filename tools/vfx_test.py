"""Раскадровка эффектов в реальном бою: python tools/vfx_test.py OUT.png [mission]

Строки: малый воздушный взрыв, сбитый истребитель (падение), бомбардировщик,
наземный взрыв, топливный склад; столбцы — моменты времени.
"""
import os
import sys
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402

OUT = sys.argv[1]
MID = sys.argv[2] if len(sys.argv) > 2 else "2-1"
TIMES = (0.03, 0.1, 0.2, 0.35, 0.55, 0.8, 1.1, 1.5)
CELL = 96


def main():
    from aces.app import App
    from aces import campaign_data as C
    from aces.scenes import battle
    from aces.game import vfx
    from aces.game.entities import AirEnemy
    app = App()
    app.loading()
    m = {x["id"]: x for x in C.MISSIONS}[MID]

    def fresh():
        random.seed(3)
        sc = battle.BattleScene(app, m)
        w = sc.world
        w.waves = []
        w.gspawns = []
        w.player.x = -500
        w.player.invuln = 99
        w.state = "play"
        return sc, w

    def kill(eid):
        def f(w):
            e = AirEnemy(w, eid, 144, 120, "dive")
            e.vx, e.vy = 30, 50
            w.enemies.append(e)
            e.damage(1e9)
        return f

    rows = [
        ("small", lambda w: w.explode(144, 180, "small")),
        ("fighter", kill("bf109")),
        ("bomber", kill("he111")),
        ("ground", lambda w: w.explode(144, 180, "mid", ground=True)),
        ("fuel", lambda w: w.explode(144, 180, "big", ground=True, fuel=True)),
        ("hit", lambda w: [vfx.hit(w, 144 + k * 6, 180, armored=k % 2) for k in range(3)]),
    ]
    sheet = pygame.Surface((CELL * len(TIMES), CELL * len(rows)))
    for ri, (name, fn) in enumerate(rows):
        sc, w = fresh()
        for _ in range(5):
            sc.update(1 / 60, None) if False else w.update(1 / 60, _Inp(), True)
        fn(w)
        t = 0.0
        for ci, T in enumerate(TIMES):
            while t < T:
                w.update(1 / 60, _Inp(), False)
                t += 1 / 60
            field = pygame.Surface((288, 360))
            w.draw(field)
            cy = 120 if name in ("fighter", "bomber") else 180
            sheet.blit(field, (ci * CELL, ri * CELL), (144 - CELL // 2, cy - CELL // 3, CELL, CELL))
    for ci in range(1, len(TIMES)):
        sheet.fill((0, 0, 0), (ci * CELL, 0, 1, sheet.get_height()))
    for ri in range(1, len(rows)):
        sheet.fill((0, 0, 0), (0, ri * CELL, sheet.get_width(), 1))
    pygame.image.save(pygame.transform.scale(sheet, (sheet.get_width() * 2, sheet.get_height() * 2)), OUT)
    print("saved", OUT)


class _Inp:
    mouse = None
    click = rclick = mouse_held = mouse_moved = False
    wheel = 0

    def pressed(self, a):
        return False

    def held(self, a):
        return False

    def axis(self):
        return 0, 0


main()
