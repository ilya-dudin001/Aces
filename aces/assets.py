"""Кэш всех сгенерированных спрайтов."""
import pygame

from .gfx import planes, plane_specs, fx, ground
from .gfx import vfx as VG

player = {}
_enemy = {}
_boss = {}
_ground = {}
explosions = {}
smoke = None
smoke_light = None
splash = None
bul = None
pickups = {}
clouds = []
clouds_high = []
cloud_shadows = []
vfx = {}


def _gs(spec):
    return planes.scale_spec(spec, plane_specs.GAME_SCALE, lod=1)


_lod = {}


def plane_lod(pid, skin=None, k=3):
    """Самолёт игрока, отрисованный заново в k раз крупнее (ангар, портрет HUD)."""
    key = (pid, skin or "default", k)
    s = _lod.get(key)
    if s is None:
        spec = dict(plane_specs.PLAYER[pid])
        if skin and skin != "default":
            from . import skins_data
            spec.update(skins_data.skin(pid, skin)["ov"])
        sp = planes.scale_spec(spec, k)
        sp["banks"] = (0,)
        s = planes.render(sp)
        _lod[key] = s
        if len(_lod) > 12:
            _lod.pop(next(iter(_lod)))
    return s


def load(progress=None):
    """Генерирует основные ресурсы. progress(доля, текст) — колбэк для экрана загрузки."""
    global smoke, smoke_light, splash, bul
    steps = list(plane_specs.PLAYER.items())
    total = len(steps) + 8
    i = 0
    for pid, spec in steps:
        player[pid] = planes.render(_gs(spec))
        i += 1
        if progress:
            progress(i / total, "Сборка самолётов: " + pid.upper())
    for name, R, n in (("tiny", 6, 9), ("small", 11, 12), ("mid", 18, 14), ("big", 28, 16)):
        vfx["fire_" + name] = [VG.fireball_frames(R, n, seed=R * 7 + k) for k in range(3)]
        explosions[name] = vfx["fire_" + name][0]
        i += 1
        if progress:
            progress(i / total, "Пиротехника...")
    load_vfx()
    smoke = vfx["puff_dark"]

    smoke_light = vfx["puff_light"][:6]
    splash = vfx["wake"]
    bul = fx.bullets()
    bul.update(vfx["shots"])
    for k in fx.PICKUPS:
        pickups[k] = fx.pickup_frames(k)
    i += 1
    if progress:
        progress(i / total, "Погода...")
    for s in range(6):
        c = VG.cloud(84 + s * 16, 50 + s * 8, seed=s * 7 + 1)
        clouds.append(c)
        hi = c.copy()
        hi.fill((255, 255, 255, 140), special_flags=pygame.BLEND_RGBA_MULT)
        clouds_high.append(hi)
        cloud_shadows.append(VG.cloud_shadow(c))
    i += 3
    if progress:
        progress(1.0, "Готово")


def _levels(surf, n=3):
    out = []
    for k in range(n):
        f = 1 - k / n
        c = surf.copy()
        c.fill((int(255 * f),) * 3, special_flags=pygame.BLEND_MULT)
        out.append(c)
    return out


def load_vfx():
    """Библиотека эффектов (см. aces/gfx/vfx.py и docs/ASSET_CATALOG.md)."""
    V = vfx
    V["fire_fuel"] = [VG.fireball_frames(24, 16, seed=91 + k, hot=1.8) for k in range(2)]
    V["flash_s"] = _levels(VG.flash_sprite(9, 6, col=(255, 220, 140)))
    V["flash_m"] = _levels(VG.flash_sprite(15, 8))
    V["flash_l"] = _levels(VG.flash_sprite(24, 8))
    V["hit"] = _levels(VG.flash_sprite(5, 4, col=(255, 230, 160)), 2)
    V["muzzle"] = _levels(VG.flash_sprite(4, 4, col=(255, 210, 110)), 2)
    V["ring_m"] = VG.ring_frames(18, 7)
    V["ring_l"] = VG.ring_frames(34, 8, width=2.2)
    V["puff_tiny_dark"] = VG.puff_frames(2.5, 6, "dark", seed=4)
    V["puff_dark"] = VG.puff_frames(4.5, 8, "dark", seed=5)
    V["puff_grey"] = VG.puff_frames(4.5, 8, "grey", seed=6)
    V["puff_big"] = VG.puff_frames(9, 10, "dark", seed=7)
    V["puff_light"] = VG.puff_frames(6, 8, "light", seed=8)
    V["puff_dust"] = VG.puff_frames(7, 8, "dust", seed=9)
    V["puff_steam"] = VG.puff_frames(5, 8, "steam", seed=10)
    V["puff_fire"] = VG.puff_frames(3.5, 6, "dark", seed=11, fire_start=True)[:3]
    V["splash"] = VG.splash_frames(8, 9, seed=12)
    V["splash_l"] = VG.splash_frames(14, 11, seed=13)
    V["wake"] = VG.wake_frames()
    V["scorch_s"] = VG.scorch(7, 14)
    V["scorch_l"] = VG.scorch(13, 15)
    V["glow_y"] = VG.glow_sprite(4, (120, 90, 30))
    V["glow_r"] = VG.glow_sprite(5, (110, 30, 30))
    V["water_glint"] = VG.water_glint_frames()
    # вражеские снаряды: белое ядро, насыщенный ободок, тёмный контур — читаются на любом фоне
    V["shots"] = {
        "e_small": VG.enemy_shot_frames(2),
        "e_mid": VG.enemy_shot_frames(3, pal=[(255, 252, 228), (255, 186, 90), (236, 96, 30), (110, 30, 16)]),
        "e_big": VG.enemy_shot_frames(4, pal=[(255, 255, 236), (255, 120, 170), (210, 30, 110), (90, 10, 50)]),
    }


_charred = {}


def charred(surf):
    r = _charred.get(id(surf))
    if r is None:
        r = VG.charred(surf)
        _charred[id(surf)] = r
        if len(_charred) > 300:
            _charred.clear()
    return r


_skin = {}


def plane(pid, skin=None):
    """Самолёт игрока в выбранной окраске."""
    if not skin or skin == "default":
        return player[pid]
    key = (pid, skin)
    s = _skin.get(key)
    if s is None:
        from . import skins_data
        spec = dict(plane_specs.PLAYER[pid])
        spec.update(skins_data.skin(pid, skin)["ov"])
        s = planes.render(_gs(spec))
        _skin[key] = s
    return s


_ally = {}


def ally(aid):
    s = _ally.get(aid)
    if s is None:
        s = planes.render(_gs(plane_specs.ALLY[aid]))
        _ally[aid] = s
    return s


def enemy(eid, theater=None):
    key = (eid, theater)
    s = _enemy.get(key)
    if s is None:
        spec = dict(plane_specs.ENEMY[eid])
        if theater and theater in plane_specs.THEATER_TINTS and eid not in ("me262", "me163", "v1"):
            spec.update(plane_specs.THEATER_TINTS[theater])
        s = planes.render(_gs(spec), flip=True)
        _enemy[key] = s
    return s


def boss_plane(bid):
    s = _boss.get(bid)
    if s is None:
        s = planes.render(plane_specs.BOSS[bid], flip=True)
        _boss[bid] = s
    return s


def g(name, *args):
    """Наземный спрайт по имени функции из gfx.ground с кэшированием."""
    key = (name,) + args
    s = _ground.get(key)
    if s is None:
        s = getattr(ground, name)(*args)
        _ground[key] = s
    return s


_rot = {}


def rotated(surf, angle_deg, step=8):
    """Кэшированный поворот (угол квантуется)."""
    a = int(round(angle_deg / step)) * step % 360
    key = (id(surf), a)
    r = _rot.get(key)
    if r is None:
        r = pygame.transform.rotate(surf, a)
        _rot[key] = r
        if len(_rot) > 4000:
            _rot.clear()
    return r


_flash = {}


def flash_of(surf):
    r = _flash.get(id(surf))
    if r is None:
        r = ground.flash(surf)
        _flash[id(surf)] = r
    return r


_tint = {}


def tint_of(surf):
    """Красноватый отблеск попадания (для крупных целей)."""
    r = _tint.get(id(surf))
    if r is None:
        r = surf.copy()
        r.fill((46, 26, 14, 0), special_flags=pygame.BLEND_RGBA_ADD)
        _tint[id(surf)] = r
    return r


_wreck = {}


def wreck_of(surf):
    r = _wreck.get(id(surf))
    if r is None:
        r = ground.wrecked(surf, seed=id(surf) % 97)
        _wreck[id(surf)] = r
    return r
