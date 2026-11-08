"""Кэш всех сгенерированных спрайтов."""
import pygame

from .gfx import planes, plane_specs, fx, ground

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


def load(progress=None):
    """Генерирует основные ресурсы. progress(доля, текст) — колбэк для экрана загрузки."""
    global smoke, smoke_light, splash, bul
    steps = list(plane_specs.PLAYER.items())
    total = len(steps) + 8
    i = 0
    for pid, spec in steps:
        player[pid] = planes.render(spec)
        i += 1
        if progress:
            progress(i / total, "Сборка самолётов: " + pid.upper())
    for name, R, n in (("tiny", 6, 7), ("small", 11, 9), ("mid", 18, 10), ("big", 30, 12)):
        explosions[name] = fx.explosion_frames(R, n, seed=R)
        i += 1
        if progress:
            progress(i / total, "Пиротехника...")
    smoke = fx.smoke_frames(5, 6, True)
    smoke_light = fx.smoke_frames(4, 6, False)
    splash = fx.splash_frames()
    bul = fx.bullets()
    for k in fx.PICKUPS:
        pickups[k] = fx.pickup_frames(k)
    i += 1
    if progress:
        progress(i / total, "Погода...")
    for s in range(4):
        c = fx.cloud(70 + s * 14, 40 + s * 6, seed=s * 7 + 1)
        clouds.append(c)
        hi = c.copy()
        hi.fill((255, 255, 255, 150), special_flags=pygame.BLEND_RGBA_MULT)
        clouds_high.append(hi)
        cloud_shadows.append(fx.cloud_shadow(c))
    i += 3
    if progress:
        progress(1.0, "Готово")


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
        s = planes.render(spec)
        _skin[key] = s
    return s


_ally = {}


def ally(aid):
    s = _ally.get(aid)
    if s is None:
        s = planes.render(plane_specs.ALLY[aid])
        _ally[aid] = s
    return s


def enemy(eid, theater=None):
    key = (eid, theater)
    s = _enemy.get(key)
    if s is None:
        spec = dict(plane_specs.ENEMY[eid])
        if theater and theater in plane_specs.THEATER_TINTS and eid not in ("me262", "me163", "v1"):
            spec.update(plane_specs.THEATER_TINTS[theater])
        s = planes.render(spec, flip=True)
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
