"""Визуальные описания самолётов (параметры для gfx.planes.render)."""

# ---- Цвета эпохи ----
RAF_GREEN = (72, 86, 52)
RAF_EARTH = (112, 92, 60)
RAF_GREY = (116, 120, 122)
SKY = (176, 192, 164)
OLIVE = (94, 96, 58)
METAL = (178, 182, 188)
VVS_GREY = (122, 132, 138)
VVS_GREY2 = (88, 98, 108)
VVS_GREEN = (82, 98, 56)
BLACKGREEN = (42, 48, 36)
RLM74 = (92, 98, 104)
RLM75 = (118, 116, 124)
RLM76 = (150, 164, 176)
RLM70 = (52, 64, 44)
RLM71 = (76, 88, 58)
RLM79 = (176, 148, 98)
RLM80 = (88, 100, 62)
YELLOW = (214, 178, 44)

STD_FUSE = [(0, 1.0), (0.05, 2.0), (0.2, 2.7), (0.45, 2.5), (0.75, 1.3), (1.0, 0.5)]

PLAYER = {
    "hurricane": dict(
        len=28, fuse=[(0, 1.3), (0.06, 2.2), (0.22, 2.9), (0.45, 2.7), (0.76, 1.4), (1, 0.5)],
        wing=dict(y=8, root=10, tip=5, span=15, sweep=0.6, shape="rounded"),
        tail=dict(y=23, root=5, tip=3, span=6, shape="rounded"), fins=[(0, 21, 28)],
        canopy=[(10, 5, 1.3)], prop=dict(r=5, blades=3),
        col=RAF_EARTH, col2=RAF_GREEN, camo="blotch", seed=4, mark="raf", band=SKY, band_t=0.83,
        spinner=(30, 30, 30), gun_u=(0.38, 0.5)),
    "p40": dict(
        len=29, fuse=[(0, 1.6), (0.07, 2.4), (0.22, 2.8), (0.45, 2.5), (0.78, 1.2), (1, 0.5)],
        wing=dict(y=9, root=10, tip=5, span=15, sweep=0.4, shape="rounded"),
        tail=dict(y=24, root=5, tip=3, span=6, shape="rounded"), fins=[(0, 22, 29)],
        canopy=[(10, 5, 1.3)], prop=dict(r=5, blades=3),
        col=OLIVE, col2=(84, 88, 54), camo="blotch", seed=8, mark="usaf", nose=(232, 232, 226), nose_t=0.05,
        spinner=(230, 230, 220), gun_u=(0.33, 0.43)),
    "yak3": dict(
        len=27, fuse=[(0, 1.0), (0.06, 2.0), (0.24, 2.4), (0.5, 2.2), (0.78, 1.1), (1, 0.4)],
        wing=dict(y=9, root=9, tip=4, span=13, sweep=1.0, shape="tapered"),
        tail=dict(y=22, root=5, tip=3, span=5, shape="rounded"), fins=[(0, 20, 27)],
        canopy=[(10, 5, 1.2)], prop=dict(r=5, blades=3),
        col=VVS_GREY, col2=VVS_GREY2, camo="blotch", seed=21, mark="vvs", spinner=(190, 30, 30),
        nose=(190, 30, 30), nose_t=0.06, gun_u=(0.15, 0.2)),
    "spitfire": dict(
        len=29, fuse=[(0, 1.0), (0.05, 1.9), (0.22, 2.5), (0.46, 2.3), (0.78, 1.1), (1, 0.4)],
        wing=dict(y=8, root=11, tip=3, span=16, sweep=0.0, shape="elliptic"),
        tail=dict(y=23, root=5, tip=2, span=6, shape="elliptic"), fins=[(0, 21, 29)],
        canopy=[(10, 5, 1.2)], prop=dict(r=6, blades=4),
        col=RAF_GREY, col2=RAF_GREEN, camo="blotch", seed=6, mark="raf", band=SKY, band_t=0.84,
        spinner=SKY, gun_u=(0.32, 0.46)),
    "il2": dict(
        len=32, fuse=[(0, 1.4), (0.06, 2.6), (0.22, 3.3), (0.45, 3.0), (0.75, 1.5), (1, 0.6)],
        wing=dict(y=10, root=11, tip=5, span=18, sweep=2.0, shape="tapered"),
        tail=dict(y=26, root=6, tip=3, span=7, shape="rounded"), fins=[(0, 24, 32)],
        canopy=[(9, 10, 1.4)], prop=dict(r=6, blades=3),
        col=VVS_GREEN, col2=BLACKGREEN, camo="blotch", seed=31, mark="vvs", spinner=(200, 200, 200),
        nose=(236, 236, 230), nose_t=0.04, gun_u=(0.3, 0.42), fuse_mark=27),
    "p47": dict(
        len=33, fuse=[(0, 2.4), (0.06, 3.2), (0.2, 3.7), (0.45, 3.3), (0.78, 1.5), (1, 0.6)],
        wing=dict(y=11, root=12, tip=4, span=17, sweep=0.0, shape="elliptic"),
        tail=dict(y=27, root=6, tip=3, span=7, shape="elliptic"), fins=[(0, 25, 33)],
        canopy=[(12, 5, 1.5)], prop=dict(r=7, blades=4),
        col=METAL, col2=OLIVE, camo=None, mark="usaf", invasion=True, nose=(200, 44, 40), nose_t=0.06,
        spinner=(200, 44, 40), gun_u=(0.36, 0.44, 0.52), panels=(0.3, 0.5, 0.66)),
    "p38": dict(
        len=34, fuse=[(0, 1.4), (0.05, 2.2), (0.2, 2.5), (0.45, 2.2), (0.56, 1.0), (0.58, 0.0), (1, 0.0)],
        engines=[dict(x=7, y=2, len=32, hw=2.0, taper_from=0.85)],
        wing=dict(y=10, root=9, tip=4, span=19, sweep=0.0, shape="tapered"),
        tail=dict(y=29, root=4, tip=4, span=9, shape="straight"), fins=[(7, 27, 34)],
        canopy=[(6, 6, 1.4)], prop=dict(r=5, blades=3), nose_prop=False,
        col=METAL, col2=OLIVE, camo=None, mark="usaf", mark_u=0.78, nose=(30, 30, 30), nose_t=0.05,
        spinner=(200, 200, 200), gun_u=(0.05, 0.08), exhaust=False),
    "la7": dict(
        len=28, fuse=[(0, 2.4), (0.08, 3.0), (0.25, 2.8), (0.5, 2.3), (0.78, 1.1), (1, 0.4)],
        wing=dict(y=9, root=10, tip=4, span=15, sweep=1.2, shape="tapered"),
        tail=dict(y=23, root=5, tip=3, span=6, shape="rounded"), fins=[(0, 21, 28)],
        canopy=[(11, 5, 1.3)], prop=dict(r=6, blades=3),
        col=VVS_GREY, col2=VVS_GREY2, camo="blotch", seed=41, mark="vvs", spinner=(240, 240, 240),
        nose=(196, 34, 30), nose_t=0.12, gun_u=(0.12, 0.16)),
    "p51": dict(
        len=31, fuse=[(0, 1.2), (0.05, 2.1), (0.22, 2.6), (0.5, 2.4), (0.8, 1.2), (1, 0.5)],
        wing=dict(y=10, root=11, tip=5, span=17, sweep=0.8, shape="tapered"),
        tail=dict(y=25, root=5, tip=3, span=7, shape="rounded"), fins=[(0, 23, 31)],
        canopy=[(12, 5, 1.4)], prop=dict(r=6, blades=4),
        col=METAL, camo=None, mark="usaf", invasion=True, nose=(220, 190, 40), nose_t=0.12,
        nose_pattern="checker", nose2=(30, 30, 30), spinner=(200, 40, 40), gun_u=(0.32, 0.4, 0.48),
        frames=False),
    "mosquito": dict(
        len=34, fuse=[(0, 1.4), (0.05, 2.2), (0.2, 2.6), (0.5, 2.2), (0.8, 1.2), (1, 0.4)],
        engines=[dict(x=7, y=6, len=14, hw=2.2)],
        wing=dict(y=12, root=10, tip=5, span=20, sweep=1.0, shape="rounded"),
        tail=dict(y=28, root=5, tip=3, span=8, shape="rounded"), fins=[(0, 26, 34)],
        canopy=[(7, 5, 1.6)], prop=dict(r=5, blades=3), nose_prop=False,
        col=RAF_GREY, col2=RAF_GREEN, camo="blotch", seed=12, mark="raf", band=SKY, band_t=0.86,
        spinner=SKY, gun_u=(0.05, 0.08), invasion=True),
    "tempest": dict(
        len=33, fuse=[(0, 1.6), (0.06, 2.4), (0.22, 2.9), (0.48, 2.6), (0.8, 1.2), (1, 0.5)],
        wing=dict(y=10, root=12, tip=4, span=17, sweep=0.0, shape="elliptic"),
        tail=dict(y=26, root=6, tip=3, span=7, shape="elliptic"), fins=[(0, 24, 33)],
        canopy=[(12, 5, 1.4)], prop=dict(r=7, blades=4),
        col=RAF_GREY, col2=RAF_GREEN, camo="blotch", seed=17, mark="raf", band=SKY, band_t=0.84,
        invasion=True, spinner=SKY, gun_u=(0.3, 0.38)),
    "meteor": dict(
        len=36, fuse=[(0, 1.2), (0.06, 1.9), (0.22, 2.2), (0.5, 2.0), (0.8, 1.1), (1, 0.5)],
        engines=[dict(x=8, y=9, len=14, hw=2.5, taper_from=0.75)],
        wing=dict(y=12, root=10, tip=6, span=18, sweep=0.5, shape="rounded"),
        tail=dict(y=30, root=4, tip=3, span=7, shape="rounded"), fins=[(0, 28, 36)],
        canopy=[(6, 6, 1.4)], jet=True,
        col=(152, 158, 150), col2=RAF_GREEN, camo="blotch", seed=25, mark="raf", band=SKY, band_t=0.85,
        gun_u=(0.04, 0.06), exhaust=False),
}

# ---- Противник (рисуется носом вниз) ----
ENEMY = {
    "bf109": dict(
        len=27, fuse=[(0, 1.0), (0.05, 1.9), (0.22, 2.4), (0.46, 2.2), (0.78, 1.0), (1, 0.4)],
        wing=dict(y=8, root=9, tip=5, span=13, sweep=0.6, shape="tapered"),
        tail=dict(y=22, root=5, tip=3, span=5, shape="rounded"), fins=[(0, 20, 27)],
        canopy=[(9, 5, 1.2)], prop=dict(r=5, blades=3),
        col=RLM75, col2=RLM74, camo="blotch", seed=51, mark="cross", nose=YELLOW, nose_t=0.08,
        band=(230, 230, 230), band_t=0.8, spinner=(30, 30, 30)),
    "fw190": dict(
        len=26, fuse=[(0, 2.3), (0.08, 2.9), (0.26, 2.7), (0.5, 2.2), (0.8, 1.0), (1, 0.4)],
        wing=dict(y=8, root=10, tip=5, span=14, sweep=1.0, shape="tapered"),
        tail=dict(y=21, root=5, tip=3, span=6, shape="rounded"), fins=[(0, 19, 26)],
        canopy=[(10, 5, 1.3)], prop=dict(r=6, blades=3),
        col=RLM75, col2=RLM74, camo="splinter", seed=52, mark="cross", band=YELLOW, band_t=0.82,
        spinner=(240, 240, 240)),
    "bf110": dict(
        len=33, fuse=[(0, 1.2), (0.05, 2.0), (0.2, 2.3), (0.5, 2.1), (0.8, 1.1), (1, 0.6)],
        engines=[dict(x=7, y=5, len=13, hw=2.3)],
        wing=dict(y=10, root=9, tip=5, span=19, sweep=0.5, shape="rounded"),
        tail=dict(y=28, root=4, tip=4, span=8, shape="straight"), fins=[(8, 27, 33)],
        canopy=[(6, 11, 1.4)], prop=dict(r=5, blades=3), nose_prop=False,
        col=RLM76, col2=RLM74, camo="mottle", seed=53, mark="cross", nose=(230, 230, 225), nose_t=0.05,
        spinner=(240, 240, 240)),
    "ju87": dict(
        len=31, fuse=[(0, 1.4), (0.06, 2.3), (0.22, 2.5), (0.5, 2.2), (0.8, 1.1), (1, 0.5)],
        wing=dict(y=9, root=10, tip=5, span=18, sweep=0.2, shape="tapered", kink=0.32),
        tail=dict(y=25, root=6, tip=4, span=7, shape="rounded"), fins=[(0, 23, 31)],
        canopy=[(8, 10, 1.4)], prop=dict(r=5, blades=3),
        col=RLM71, col2=RLM70, camo="splinter", seed=54, mark="cross", nose=YELLOW, nose_t=0.06,
        spinner=(240, 240, 240), wingtip=YELLOW),
    "me262": dict(
        len=34, fuse=[(0, 1.0), (0.05, 2.0), (0.25, 2.5), (0.55, 2.2), (0.82, 1.1), (1, 0.4)],
        engines=[dict(x=8, y=9, len=14, hw=2.2, taper_from=0.75)],
        wing=dict(y=11, root=9, tip=5, span=17, sweep=5.0, shape="tapered"),
        tail=dict(y=28, root=4, tip=3, span=7, shape="tapered", sweep=1.5), fins=[(0, 27, 34)],
        canopy=[(11, 5, 1.3)], jet=True,
        col=(122, 128, 112), col2=(82, 92, 72), camo="mottle", seed=55, mark="cross", exhaust=False,
        nose=(140, 140, 150), nose_t=0.05),
    "me163": dict(
        len=18, fuse=[(0, 1.6), (0.1, 2.4), (0.4, 2.6), (0.8, 1.8), (1, 0.8)],
        wing=dict(y=4, root=9, tip=4, span=12, sweep=6.0, shape="tapered"),
        fins=[(0, 11, 18)], canopy=[(4, 4, 1.3)], jet=True,
        col=(134, 128, 108), col2=(92, 98, 80), camo="mottle", seed=56, mark="cross", exhaust=False,
        mark_u=0.7, mark_r=1.8),
    "he111": dict(
        len=48, fuse=[(0, 2.6), (0.06, 3.4), (0.2, 3.7), (0.55, 3.2), (0.85, 1.6), (1, 0.6)],
        engines=[dict(x=11, y=9, len=17, hw=3.0)],
        wing=dict(y=14, root=15, tip=7, span=34, sweep=3.0, shape="rounded"),
        tail=dict(y=41, root=7, tip=4, span=12, shape="rounded"), fins=[(0, 39, 48)],
        canopy=[(0, 8, 2.6)], glass=[(0, 24, 1.4)], prop=dict(r=6, blades=3), nose_prop=False,
        col=RLM71, col2=RLM70, camo="splinter", camo_scale=1.6, seed=57, mark="cross", mark_r=3.4,
        mark_u=0.7, spinner=(40, 40, 40), panels=(0.3, 0.5, 0.7)),
    "ju88": dict(
        len=44, fuse=[(0, 2.2), (0.06, 3.0), (0.2, 3.2), (0.55, 2.8), (0.85, 1.4), (1, 0.5)],
        engines=[dict(x=10, y=9, len=16, hw=3.0)],
        wing=dict(y=14, root=12, tip=6, span=30, sweep=1.0, shape="tapered"),
        tail=dict(y=37, root=6, tip=4, span=11, shape="rounded"), fins=[(0, 35, 44)],
        canopy=[(1, 9, 2.4)], prop=dict(r=6, blades=3), nose_prop=False,
        col=RLM76, col2=RLM74, camo="wave", seed=58, mark="cross", mark_r=3.2, mark_u=0.68,
        spinner=(240, 240, 240), panels=(0.3, 0.5, 0.7)),
    "fw189": dict(
        len=36, fuse=[(0, 2.4), (0.06, 2.8), (0.2, 2.8), (0.38, 2.2), (0.42, 0.0), (1, 0.0)],
        engines=[dict(x=8, y=4, len=32, hw=2.1, taper_from=0.85)],
        wing=dict(y=11, root=9, tip=4, span=19, sweep=0.5, shape="tapered"),
        tail=dict(y=31, root=4, tip=4, span=10, shape="straight"), fins=[(8, 30, 36)],
        canopy=[(0, 13, 2.2)], prop=dict(r=5, blades=3), nose_prop=False,
        col=RLM71, col2=RLM70, camo="splinter", seed=59, mark="cross", mark_u=0.8, exhaust=False),
}

ENEMY.update({
    "v1": dict(
        len=22, fuse=[(0, 0.9), (0.12, 1.5), (0.7, 1.5), (1, 0.7)],
        engines=[dict(x=0, y=12, len=11, hw=1.3, taper_from=0.8)],
        wing=dict(y=8, root=4, tip=4, span=7, shape="straight"),
        tail=dict(y=17, root=3, tip=2, span=4, shape="straight"), jet=True,
        col=(112, 116, 100), col2=(90, 96, 80), camo=None, exhaust=False, mark=None, banks=(0,), frames=False),
    "ju52": dict(
        len=40, fuse=[(0, 2.4), (0.06, 3.0), (0.2, 3.3), (0.6, 2.9), (0.88, 1.3), (1, 0.6)],
        engines=[dict(x=10, y=10, len=10, hw=2.4)],
        wing=dict(y=12, root=13, tip=6, span=30, sweep=1.0, shape="tapered"),
        tail=dict(y=33, root=6, tip=4, span=11, shape="rounded"), fins=[(0, 31, 40)],
        canopy=[(4, 4, 2.4)], prop=dict(r=5, blades=3),
        col=RLM71, col2=RLM70, camo="splinter", camo_scale=1.5, seed=65, mark="cross", mark_r=3.0, mark_u=0.68,
        spinner=(40, 40, 40), panels=(0.2, 0.3, 0.4, 0.5, 0.6, 0.7), nose=YELLOW, nose_t=0.05),
})

# Союзные бомбардировщики (носом вверх, для эскорта)
ALLY = {
    "b17": dict(
        len=56, fuse=[(0, 2.6), (0.08, 3.6), (0.3, 4.0), (0.65, 3.4), (0.9, 1.6), (1, 0.8)],
        engines=[dict(x=10, y=13, len=12, hw=2.8), dict(x=19, y=14, len=11, hw=2.6)],
        wing=dict(y=16, root=16, tip=6, span=38, sweep=1.5, shape="tapered"),
        tail=dict(y=44, root=10, tip=4, span=14, shape="rounded"), fins=[(0, 41, 56)],
        canopy=[(0, 6, 2.4), (10, 5, 2.2)], glass=[(0, 22, 1.6)], prop=dict(r=5, blades=3), nose_prop=False,
        col=METAL, col2=OLIVE, camo=None, mark="usaf", mark_r=3.4, mark_u=0.72, banks=(0,),
        panels=(0.25, 0.4, 0.55, 0.7), band=(200, 40, 40), band_t=0.9),
    "b25": dict(
        len=44, fuse=[(0, 2.2), (0.08, 3.0), (0.3, 3.2), (0.65, 2.8), (0.9, 1.4), (1, 0.8)],
        engines=[dict(x=9, y=9, len=14, hw=2.6)],
        wing=dict(y=12, root=11, tip=5, span=28, sweep=0.5, shape="tapered"),
        tail=dict(y=37, root=5, tip=5, span=10, shape="straight"), fins=[(10, 36, 44)],
        canopy=[(0, 6, 2.2), (8, 4, 2.0)], glass=[(0, 18, 1.4)], prop=dict(r=5, blades=3), nose_prop=False,
        col=(176, 150, 110), col2=OLIVE, camo="blotch", camo_scale=1.5, mark="usaf", mark_r=3.0, mark_u=0.7,
        banks=(0,), panels=(0.3, 0.5, 0.7)),
}

# Особые крупные самолёты-боссы (рендерятся тем же генератором)
BOSS = {
    "bv238": dict(
        len=96, fuse=[(0, 4.0), (0.05, 6.5), (0.2, 7.4), (0.6, 6.6), (0.86, 3.0), (1, 1.2)],
        engines=[dict(x=14, y=24, len=18, hw=3.4), dict(x=27, y=24, len=18, hw=3.4),
                 dict(x=40, y=25, len=17, hw=3.2)],
        wing=dict(y=28, root=24, tip=10, span=62, sweep=4.0, shape="rounded"),
        tail=dict(y=82, root=12, tip=7, span=20, shape="rounded"), fins=[(0, 78, 96)],
        canopy=[(10, 10, 3.4)], glass=[(0, 4, 2.6), (0, 54, 2.4)], prop=dict(r=8, blades=3), nose_prop=False,
        col=(110, 124, 138), col2=(74, 86, 98), camo="wave", camo_scale=2.0, seed=61, mark="cross",
        mark_r=6, mark_u=0.74, banks=(0,), panels=(0.2, 0.35, 0.5, 0.65, 0.8)),
    "ju390": dict(
        len=88, fuse=[(0, 3.6), (0.05, 5.4), (0.2, 6.0), (0.6, 5.4), (0.86, 2.4), (1, 1.0)],
        engines=[dict(x=13, y=22, len=17, hw=3.2), dict(x=25, y=23, len=16, hw=3.0),
                 dict(x=37, y=24, len=15, hw=3.0)],
        wing=dict(y=26, root=22, tip=8, span=58, sweep=6.0, shape="tapered"),
        tail=dict(y=74, root=11, tip=6, span=18, shape="rounded"), fins=[(0, 70, 88)],
        canopy=[(2, 10, 3.2)], glass=[(0, 40, 2.4), (0, 62, 2.2)], prop=dict(r=7, blades=3), nose_prop=False,
        col=RLM71, col2=RLM70, camo="splinter", camo_scale=2.6, seed=62, mark="cross", mark_r=6,
        mark_u=0.72, banks=(0,), panels=(0.2, 0.35, 0.5, 0.65, 0.8)),
    "horten": dict(
        len=70, fuse=[(0, 3.0), (0.1, 6.0), (0.4, 8.0), (0.75, 5.0), (1, 2.0)],
        engines=[dict(x=7, y=16, len=34, hw=3.6, taper_from=0.8), dict(x=16, y=22, len=30, hw=3.4, taper_from=0.8)],
        wing=dict(y=6, root=58, tip=10, span=72, sweep=40.0, shape="tapered"),
        canopy=[(10, 9, 2.6)], jet=True,
        col=(70, 78, 66), col2=(46, 52, 44), camo="mottle", seed=63, mark="cross", mark_r=5, mark_u=0.6,
        banks=(0,), exhaust=False, panels=(0.3, 0.6)),
    "me323": dict(
        len=74, fuse=[(0, 5.0), (0.06, 7.0), (0.2, 7.6), (0.6, 6.8), (0.86, 3.0), (1, 1.4)],
        engines=[dict(x=14, y=20, len=12, hw=2.8), dict(x=26, y=21, len=12, hw=2.8),
                 dict(x=38, y=22, len=12, hw=2.8)],
        wing=dict(y=22, root=16, tip=12, span=66, sweep=1.0, shape="straight"),
        tail=dict(y=62, root=10, tip=6, span=17, shape="rounded"), fins=[(0, 58, 74)],
        canopy=[(1, 6, 4.0)], glass=[(0, 30, 2.0), (16, 26, 1.4)], prop=dict(r=6, blades=3), nose_prop=False,
        col=RLM79, col2=RLM80, camo="wave", camo_scale=1.6, seed=64, mark="cross", mark_r=5, mark_u=0.7,
        banks=(0,), panels=(0.2, 0.35, 0.5, 0.65, 0.8)),
}

# Тематические раскраски противника под театры военных действий
THEATER_TINTS = {
    "desert": dict(col=RLM79, col2=RLM80, camo="blotch"),
    "winter": dict(col=(214, 216, 212), col2=RLM71, camo="winter"),
    "night": dict(col=(44, 46, 52), col2=(70, 74, 82), camo="mottle"),
}


# Игровой масштаб моделей: силуэты крупнее — больше места под детали
# (хитбоксы задаются отдельно в data.py, поэтому баланс не меняется).
# Боссы не масштабируются: к их геометрии привязаны огневые точки.
GAME_SCALE = 1.3
