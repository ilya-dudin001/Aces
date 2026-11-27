"""Листы-превью сгенерированных ресурсов: python tools/sheet.py vfx|planes OUT.png"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((8, 8))


def vfx_sheet():
    from aces.gfx import vfx
    rows = []
    for R, n, seed in ((7, 10, 1), (12, 12, 2), (18, 14, 3), (28, 16, 4)):
        rows.append(("fire", vfx.fireball_frames(R, n, seed)))
    rows.append(("fuel", vfx.fireball_frames(22, 14, 9, hot=1.8)))
    rows.append(("puff", vfx.puff_frames(6, 8, "dark", 1, fire_start=True) + vfx.puff_frames(6, 8, "light", 2)))
    rows.append(("dust", vfx.puff_frames(8, 8, "dust", 3) + vfx.splash_frames(10, 9)))
    rows.append(("add", [vfx.flash_sprite(10), vfx.flash_sprite(18, 6), vfx.glow_sprite(6, (255, 200, 90))]
                 + vfx.ring_frames(18) + vfx.enemy_shot_frames(2) + vfx.enemy_shot_frames(3)
                 + [vfx.spark_sprite(), vfx.tracer_sprite(), vfx.scorch(9)]))
    return rows


def plane_sheet():
    from aces.gfx import planes, plane_specs
    _r = planes.render
    k = plane_specs.GAME_SCALE if hasattr(plane_specs, "GAME_SCALE") else 1

    class _P:
        @staticmethod
        def render(s, flip=False, k=k):
            return _r(planes.scale_spec(s, k, lod=1) if hasattr(planes, "scale_spec") else s, flip)
    rows = []
    items = list(plane_specs.PLAYER.items())
    rows.append(("pl", [_P.render(s).get(0, 0) for _, s in items]))
    rows.append(("pb", [_P.render(s).get(1, 1) for _, s in items[:6]] + [_P.render(s).get(-1, 2) for _, s in items[:6]]))
    rows.append(("en", [_P.render(s, flip=True).get(0, 0) for _, s in plane_specs.ENEMY.items()]))
    rows.append(("bo", [_P.render(s, flip=True, k=1).get(0, 0) for _, s in plane_specs.BOSS.items()]))
    if hasattr(planes, "scale_spec"):
        rows.append(("lod", [_r(planes.scale_spec(plane_specs.PLAYER[p], 3)).get(0, 1) for p in ("spitfire", "p47", "p38", "il2")]))
    return rows


def main():
    kind, out = sys.argv[1], sys.argv[2]
    rows = vfx_sheet() if kind == "vfx" else plane_sheet()
    pad = 3
    W = max(sum(f.get_width() + pad for f in fr) for _, fr in rows) + pad
    H = sum(max(f.get_height() for f in fr) + pad for _, fr in rows) + pad
    bgs = [(52, 84, 118), (96, 112, 70)]
    sheet = pygame.Surface((W, H))
    y = pad
    for i, (_, fr) in enumerate(rows):
        rh = max(f.get_height() for f in fr)
        sheet.fill(bgs[i % 2], (0, y - 1, W, rh + 2))
        x = pad
        for f in fr:
            if f.get_flags() & pygame.SRCALPHA:
                sheet.blit(f, (x, y))
            else:
                sheet.blit(f, (x, y), special_flags=pygame.BLEND_ADD)
            x += f.get_width() + pad
        y += rh + pad
    k = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    pygame.image.save(pygame.transform.scale(sheet, (W * k, H * k)), out)
    print(out, W * k, H * k)


main()
