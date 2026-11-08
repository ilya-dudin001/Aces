"""Синтезированные звуки и чиптюн-музыка (numpy, без внешних файлов)."""
import numpy as np
import pygame

SR = 22050
_sounds = {}
_music = {}
_enabled = False
sfx_volume = 0.7
music_volume = 0.5
_music_channel = None
_current_music = None


_channels = 2


def _to_sound(wave, vol=1.0):
    wave = np.clip(wave * vol, -1, 1)
    data = (wave * 32000).astype(np.int16)
    if _channels == 1:
        return pygame.sndarray.make_sound(np.ascontiguousarray(data))
    arr = np.ascontiguousarray(np.repeat(data[:, None], _channels, axis=1))
    return pygame.sndarray.make_sound(arr)


def _env(n, attack=0.005, decay=None, curve=2.0):
    t = np.linspace(0, 1, n)
    e = (1 - t) ** curve
    a = int(attack * SR)
    if a > 0:
        e[:a] *= np.linspace(0, 1, a)
    return e


def _noise(n, seed=0):
    return np.random.default_rng(seed).uniform(-1, 1, n)


def _lowpass(x, k):
    # простой однополюсный фильтр
    y = np.empty_like(x)
    acc = 0.0
    a = k
    for i in range(len(x)):
        acc += a * (x[i] - acc)
        y[i] = acc
    return y


def _lp_fast(x, k):
    """Быстрый ФНЧ через свёртку экспоненциальным ядром."""
    n = int(min(len(x), max(4, 3 / max(k, 1e-3))))
    kern = (1 - k) ** np.arange(n) * k
    return np.convolve(x, kern)[:len(x)]


def _square(freq, n, duty=0.5):
    t = np.arange(n) / SR
    ph = np.cumsum(np.broadcast_to(freq, (n,)) / SR) if np.ndim(freq) else freq * t
    return np.where((ph % 1.0) < duty, 1.0, -1.0)


def _tri(freq, n):
    ph = np.cumsum(np.broadcast_to(freq, (n,)) / SR) if np.ndim(freq) else freq * np.arange(n) / SR
    return 2 * np.abs(2 * (ph % 1.0) - 1) - 1


def _make_sfx():
    S = {}
    n = int(0.06 * SR)
    S["shot"] = _to_sound(_lp_fast(_noise(n, 1), 0.5) * _env(n, 0.001, curve=3) +
                          _square(np.linspace(900, 300, n), n, 0.3) * 0.25 * _env(n, curve=4), 0.35)
    n = int(0.11 * SR)
    S["cannon"] = _to_sound(_lp_fast(_noise(n, 2), 0.25) * _env(n, 0.001, curve=2) +
                            _square(np.linspace(300, 70, n), n) * 0.35 * _env(n, curve=3), 0.5)
    n = int(0.05 * SR)
    S["hit"] = _to_sound(_square(np.linspace(1400, 600, n), n, 0.25) * _env(n, curve=3), 0.25)
    n = int(0.04 * SR)
    S["hit_metal"] = _to_sound((_square(2400, n, 0.5) * 0.5 + _noise(n, 3) * 0.5) * _env(n, curve=4), 0.22)
    n = int(0.45 * SR)
    S["boom"] = _to_sound(_lp_fast(_noise(n, 4), 0.08) * _env(n, 0.002, curve=2.2) * 2.2 +
                          _tri(np.linspace(90, 30, n), n) * 0.5 * _env(n, curve=2), 0.75)
    n = int(1.1 * SR)
    S["big_boom"] = _to_sound(_lp_fast(_noise(n, 5), 0.04) * _env(n, 0.003, curve=1.6) * 2.8 +
                              _tri(np.linspace(70, 22, n), n) * 0.6 * _env(n, curve=1.5), 0.9)
    n = int(0.25 * SR)
    S["small_boom"] = _to_sound(_lp_fast(_noise(n, 6), 0.14) * _env(n, 0.001, curve=2.5) * 1.8, 0.55)
    # Монета — двухнотное «динь»
    n1, n2 = int(0.05 * SR), int(0.12 * SR)
    coin = np.concatenate([_square(988, n1, 0.5) * 0.6, _square(1319, n2, 0.5) * _env(n2, curve=2) * 0.6])
    S["coin"] = _to_sound(coin, 0.25)
    notes = [523, 659, 784, 1047]
    seg = int(0.06 * SR)
    S["power"] = _to_sound(np.concatenate([_square(f, seg, 0.25) * 0.5 for f in notes]) *
                           np.concatenate([np.ones(seg * 3), _env(seg)]), 0.3)
    S["repair"] = _to_sound(np.concatenate([_tri(f, seg) for f in (392, 523, 659, 784)]) * 0.8, 0.35)
    n = int(0.9 * SR)
    whistle = _square(np.linspace(1800, 500, n), n, 0.5) * np.linspace(0.05, 0.4, n)
    S["whistle"] = _to_sound(whistle, 0.25)
    n = int(0.12 * SR)
    S["rocket"] = _to_sound(_lp_fast(_noise(n, 7), 0.3) * _env(n, 0.01, curve=1.5), 0.35)
    n = int(0.06 * SR)
    S["enemy_shot"] = _to_sound(_square(np.linspace(600, 200, n), n, 0.5) * _env(n, curve=2), 0.15)
    n = int(0.05 * SR)
    S["click"] = _to_sound(_square(1200, n, 0.5) * _env(n, curve=3), 0.2)
    n = int(0.07 * SR)
    S["move"] = _to_sound(_square(800, n, 0.25) * _env(n, curve=3), 0.12)
    S["buy"] = _to_sound(np.concatenate([_square(f, int(0.07 * SR), 0.5) * 0.6 for f in (659, 880, 1319)]) *
                         np.concatenate([np.ones(int(0.07 * SR) * 2), _env(int(0.07 * SR))]), 0.3)
    S["deny"] = _to_sound(np.concatenate([_square(f, int(0.09 * SR), 0.5) for f in (220, 160)]), 0.22)
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    alarm = _square(np.where((t * 3) % 1 < 0.5, 660, 520), n, 0.5) * 0.5
    S["alarm"] = _to_sound(alarm * np.minimum(1, (1.6 - t) * 4), 0.3)
    n = int(0.3 * SR)
    S["hurt"] = _to_sound((_lp_fast(_noise(n, 9), 0.2) + _square(np.linspace(300, 80, n), n) * 0.4) *
                          _env(n, curve=2), 0.5)
    seg = int(0.13 * SR)
    fan = np.concatenate([_square(f, seg, 0.5) * 0.5 + _square(f * 1.5, seg, 0.25) * 0.2
                          for f in (523, 659, 784, 1047)])
    fan = np.concatenate([fan, _square(1047, seg * 3, 0.5) * _env(seg * 3) * 0.5])
    S["victory"] = _to_sound(fan, 0.3)
    fl = np.concatenate([_tri(f, int(0.22 * SR)) for f in (392, 349, 311, 262)])
    S["fail"] = _to_sound(fl * 0.8, 0.35)
    n = int(0.35 * SR)
    S["strike"] = _to_sound(_square(np.linspace(200, 1600, n), n, 0.5) * 0.3 * _env(n, 0.05, curve=1), 0.3)
    return S


# ---------------- Музыка ----------------
NOTE = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0,
        "A#": 1, "B": 2}


def _freq(name):
    if name in ("-", "."):
        return 0
    if name[1:2] == "#":
        n, o = name[:2], int(name[2:])
    else:
        n, o = name[:1], int(name[1:])
    return 440.0 * 2 ** ((NOTE[n] + (o - 4) * 12) / 12)


def _seq(notes, step, wave, duty=0.5, vol=1.0, decay=1.5):
    out = []
    for item in notes.split():
        if "*" in item:
            nm, k = item.split("*")
            k = int(k)
        else:
            nm, k = item, 1
        n = int(step * k * SR)
        f = _freq(nm)
        if nm == "-" and out:
            # продление — тишина
            out.append(np.zeros(n))
            continue
        if f == 0:
            out.append(np.zeros(n))
            continue
        if wave == "sq":
            w = _square(f, n, duty)
        else:
            w = _tri(f, n)
        out.append(w * _env(n, 0.004, curve=decay) * vol)
    return np.concatenate(out)


def _drums(pattern, step, bars):
    out = []
    for _ in range(bars):
        for ch in pattern:
            n = int(step * SR)
            if ch == "k":
                w = _tri(np.linspace(150, 40, n), n) * _env(n, curve=3) * 0.9
            elif ch == "s":
                w = _lp_fast(_noise(n, 11), 0.5) * _env(n, curve=3) * 0.5
            elif ch == "h":
                w = _noise(n, 12) * _env(n, curve=8) * 0.18
            else:
                w = np.zeros(n)
            out.append(w)
    return np.concatenate(out)


def _mix(*tracks):
    n = min(len(t) for t in tracks)
    return sum(t[:n] for t in tracks)


TRACKS = {
    "menu": dict(step=0.16,
                 lead="E4*2 G4 A4 B4*2 A4 G4 E4*2 D4 E4 G4*4 "
                      "A4*2 B4 C5 D5*2 C5 B4 A4*2 G4 A4 B4*4 "
                      "C5*2 B4 A4 G4*2 E4 G4 A4*2 G4 E4 D4*4 "
                      "E4*2 G4 B4 D5*2 B4 G4 A4*3 G4 E4*4",
                 bass="E2*4 E2*4 C3*4 D3*4 A2*4 A2*4 G2*4 B2*4 "
                      "C3*4 C3*4 A2*4 D3*4 E2*4 G2*4 A2*4 E2*4",
                 drums="k.h.s.h.k.k.s.h.", bars=8, decay=1.2),
    "battle": dict(step=0.12,
                   lead="A4 A4 C5 A4 E5 D5 C5 B4 A4 A4 C5 E5 G5*2 E5*2 "
                        "F5 F5 E5 D5 C5 D5 E5 C5 B4 G4 B4 D5 E5*4 "
                        "A4 A4 C5 A4 E5 D5 C5 B4 A4 C5 E5 A5 G5*2 E5*2 "
                        "F5 E5 D5 C5 B4 C5 D5 B4 A4*4 E4*4",
                   bass="A2 A3 A2 A3 A2 A3 A2 A3 F2 F3 F2 F3 G2 G3 G2 G3 "
                        "D2 D3 D2 D3 F2 F3 F2 F3 E2 E3 E2 E3 E2 E3 G#2 G#3 "
                        "A2 A3 A2 A3 A2 A3 A2 A3 F2 F3 F2 F3 G2 G3 G2 G3 "
                        "D2 D3 F2 F3 E2 E3 E2 E3 A2 A3 A2 A3 A2 A3 A2 A3",
                   drums="k.h.s.hkk.h.s.hh", bars=4, decay=1.6),
    "boss": dict(step=0.11,
                 lead="E5 E5 D#5 E5 B4 B4 A#4 B4 G4 G4 F#4 G4 E4*4 "
                      "F5 F5 E5 F5 C5 C5 B4 C5 A4 A4 G#4 A4 F4*4 "
                      "E5 G5 E5 B4 E5 G5 E5 B4 D#5 F#5 D#5 B4 D#5 F#5 B5*2 "
                      "C6 B5 A5 G5 F#5 E5 D#5 E5 B4*4 E4*4",
                 bass="E2 E2 E3 E2 E2 E2 E3 E2 E2 E2 E3 E2 E2 E3 E2 E3 "
                      "F2 F2 F3 F2 F2 F2 F3 F2 F2 F2 F3 F2 F2 F3 F2 F3 "
                      "E2 E3 E2 E3 E2 E3 E2 E3 B1 B2 B1 B2 B1 B2 B1 B2 "
                      "C2 C3 C2 C3 B1 B2 B1 B2 E2 E3 E2 E3 E2 E3 E2 E3",
                 drums="k.hkshk.k.hkshkh", bars=4, decay=1.8),
    "hangar": dict(step=0.2,
                   lead="C5*2 E5 G5 A5*2 G5*2 F5 E5 D5 E5 C5*4 "
                        "D5*2 F5 A5 B5*2 A5*2 G5 F5 E5 D5 C5*4",
                   bass="C3*4 A2*4 F2*4 G2*4 D3*4 G2*4 C3*4 G2*4",
                   drums="k...h...s...h...", bars=4, decay=1.0),
}


def _make_track(name):
    d = TRACKS[name]
    step = d["step"]
    lead = _seq(d["lead"], step, "sq", 0.25, 0.32, d.get("decay", 1.5))
    echo = np.concatenate([np.zeros(int(step * 1.5 * SR)), lead])[:len(lead)] * 0.35
    bass = _seq(d["bass"], step, "tri", vol=0.55, decay=0.6)
    n = max(len(lead), len(bass))
    lead = np.resize(lead, n)
    echo = np.resize(echo, n)
    bass = np.resize(bass, n)
    dr = _drums(d["drums"], step, int(np.ceil(n / (len(d["drums"]) * step * SR))) + 1)[:n]
    return _to_sound(_mix(lead, echo, bass, dr * 0.8), 0.6)


def init():
    global _enabled, _sounds, _music_channel, SR, _channels
    try:
        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init(SR, -16, 2, 512, allowedchanges=0)
            except TypeError:
                pygame.mixer.init(SR, -16, 2, 512)
        freq, fmt, ch = pygame.mixer.get_init()
        SR = freq
        _channels = ch
        pygame.mixer.set_num_channels(24)
        _sounds = _make_sfx()
        _music_channel = pygame.mixer.Channel(0)
        pygame.mixer.set_reserved(1)
        _enabled = True
    except Exception as e:  # нет аудиоустройства — играем без звука
        print("Звук отключён:", e)
        _enabled = False


_last_play = {}


def play(name, vol=1.0):
    if not _enabled:
        return
    s = _sounds.get(name)
    if s is None:
        return
    now = pygame.time.get_ticks()
    if name in ("shot", "hit", "enemy_shot", "hit_metal") and now - _last_play.get(name, 0) < 45:
        return
    _last_play[name] = now
    s.set_volume(sfx_volume * vol)
    s.play()


def music(name):
    global _current_music
    if not _enabled or name == _current_music:
        return
    _current_music = name
    if name is None:
        _music_channel.fadeout(400)
        return
    snd = _music.get(name)
    if snd is None:
        snd = _make_track(name)
        _music[name] = snd
    _music_channel.set_volume(music_volume)
    _music_channel.play(snd, loops=-1, fade_ms=300)


def set_volumes(sfx, mus):
    global sfx_volume, music_volume
    sfx_volume = sfx
    music_volume = mus
    if _enabled and _music_channel:
        _music_channel.set_volume(music_volume)


def prewarm():
    if not _enabled:
        return
    for k in TRACKS:
        if k not in _music:
            _music[k] = _make_track(k)
