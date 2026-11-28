"""Синтез рок/металкор-саундтрека в стиле «MIDI + bitcrush» (numpy, без файлов).

Инструменты:
    гитара L/R  — пауэр-аккорды (прима+квинта+октава) из расстроенных пил,
                  перегруз tanh, «кабинет» (ФНЧ), приглушение ладонью (palm mute);
    бас         — пила + пульс, лёгкий перегруз, вторит ритм-гитаре октавой ниже;
    лид         — пульс + пила, вибрато на длинных нотах, эхо;
    барабаны    — бочка (свип + клик), малый (шум + тон), хэты, крэш, томы.
Мастер: сумма → bitcrush (понижение частоты и разрядности) → мягкий лимитер.

Нотация партий (шаг = 1/16):
    гитара: «D2» — приглушённый удар (chug), «D2!» — открытый аккорд,
            «-» — тянуть предыдущую ноту, «.» — глушить;
    лид:    «A4» — нота, «-» — тянуть, «.» — пауза;
    барабаны: строки по 16 символов: x — удар, G — бочка повторяет атаки гитары.
Все мелодии и риффы — оригинальные.
"""
import math
import numpy as np

NOTE = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0,
        "A#": 1, "B": 2}


def freq(name):
    if name[1:2] == "#":
        n, o = name[:2], int(name[2:])
    else:
        n, o = name[:1], int(name[1:])
    return 440.0 * 2 ** ((NOTE[n] + (o - 4) * 12) / 12)


# ---------------------------------------------------------------------------
# DSP
# ---------------------------------------------------------------------------
def _saw(f, n, sr, ph0=0.0):
    ph = (ph0 + np.cumsum(np.broadcast_to(f, (n,)).astype(np.float32) / sr)) % 1.0
    return 2 * ph - 1


def _pulse(f, n, sr, duty=0.5, ph0=0.0):
    ph = (ph0 + np.cumsum(np.broadcast_to(f, (n,)).astype(np.float32) / sr)) % 1.0
    return np.where(ph < duty, 1.0, -1.0).astype(np.float32)


def _lp(x, k):
    """Однополюсный ФНЧ (через свёртку с экспоненциальным ядром)."""
    k = min(0.999, max(1e-3, k))
    m = int(min(len(x), max(4, 4 / k)))
    kern = ((1 - k) ** np.arange(m) * k).astype(np.float32)
    return np.convolve(x, kern)[:len(x)].astype(np.float32)


def _hp(x, k):
    return x - _lp(x, k)


def _adsr(n, sr, a=0.003, d=0.1, s=0.7, r=0.02, gate=None):
    gate = n if gate is None else min(n, gate)
    e = np.full(n, s, np.float32)
    na, nd, nr = int(a * sr), int(d * sr), int(r * sr)
    na = min(na, gate)
    e[:na] = np.linspace(0, 1, max(1, na))[:na]
    dd = min(nd, gate - na)
    if dd > 0:
        e[na:na + dd] = 1 - (1 - s) * (1 - np.exp(-np.arange(dd) / max(1, nd / 4))) / (1 - math.exp(-4))
    if gate < n:
        lvl = e[gate - 1] if gate > 0 else 0
        rr = min(nr, n - gate)
        e[gate:gate + rr] = lvl * np.linspace(1, 0, max(1, rr))[:rr]
        e[gate + rr:] = 0
    return e


def _exp_env(n, sr, tau):
    return np.exp(-np.arange(n) / (tau * sr)).astype(np.float32)


def _gate(env, g, sr, r=0.006):
    """Мягкое глушение после g: короткий спад вместо обрыва (без щелчков)."""
    if g >= len(env):
        return env
    rr = min(int(r * sr), len(env) - g)
    env[g:g + rr] *= np.linspace(1, 0, max(1, rr))[:rr]
    env[g + rr:] = 0
    return env


# ---------------------------------------------------------------------------
# Инструменты
# ---------------------------------------------------------------------------
class Kit:
    def __init__(self, sr):
        self.sr = sr
        rng = np.random.default_rng(7)
        n = int(0.32 * sr)
        t = np.arange(n) / sr
        f = 48 + 110 * np.exp(-t / 0.035)
        ph = np.cumsum(f / sr)
        kick = np.sin(2 * np.pi * ph) * _exp_env(n, sr, 0.16)
        click = rng.uniform(-1, 1, n) * _exp_env(n, sr, 0.003)
        self.kick = np.tanh((kick * 1.6 + click * 0.6) * 1.4).astype(np.float32)
        n = int(0.28 * sr)
        nz = _hp(rng.uniform(-1, 1, n).astype(np.float32), 0.25)
        body = np.sin(2 * np.pi * 186 * np.arange(n) / sr) * _exp_env(n, sr, 0.05)
        self.snare = np.tanh((nz * _exp_env(n, sr, 0.11) * 1.3 + body * 0.9) * 1.3).astype(np.float32)
        n = int(0.06 * sr)
        self.hat = (_hp(rng.uniform(-1, 1, n).astype(np.float32), 0.6) * _exp_env(n, sr, 0.018) * 0.55)
        n = int(0.32 * sr)
        self.ohat = (_hp(rng.uniform(-1, 1, n).astype(np.float32), 0.6) * _exp_env(n, sr, 0.12) * 0.45)
        n = int(1.6 * sr)
        cr = _hp(rng.uniform(-1, 1, n).astype(np.float32), 0.45)
        ring = np.sign(np.sin(2 * np.pi * 523 * np.arange(n) / sr)) * 0.15
        self.crash = ((cr + ring) * _exp_env(n, sr, 0.55) * 0.5).astype(np.float32)
        self.china = ((cr * np.sign(np.sin(2 * np.pi * 311 * np.arange(n) / sr)) * 0.5 + cr * 0.5)
                      * _exp_env(n, sr, 0.3) * 0.55).astype(np.float32)
        self.toms = {}
        for name, f0 in (("t1", 210), ("t2", 160), ("t3", 115), ("t4", 72)):
            n = int((0.9 if name == "t4" else 0.35) * sr)
            t = np.arange(n) / sr
            ph = np.cumsum((f0 * (1 + 0.5 * np.exp(-t / 0.04))) / sr)
            tau = 0.42 if name == "t4" else 0.14  # t4 — литавра
            self.toms[name] = (np.tanh(np.sin(2 * np.pi * ph) * 1.5) * _exp_env(n, sr, tau) * 0.8
                               ).astype(np.float32)


def guitar_note(f, n, sr, mute, seed, drive=9.0, tone=0.42, gate=None):
    """Пауэр-аккорд с перегрузом. mute — приглушение ладонью."""
    rng = np.random.default_rng(seed)
    x = np.zeros(n, np.float32)
    for k, amp in ((1.0, 1.0), (2 ** (7 / 12), 0.8), (2.0, 0.55)):
        for det in (0.996, 1.004):
            x += _saw(f * k * det, n, sr, rng.random()) * amp
    x *= 0.22
    if mute:
        x = _lp(x, 0.12)
        env = _exp_env(n, sr, 0.075)
        env[:int(0.002 * sr)] *= np.linspace(0, 1, int(0.002 * sr))
        _gate(env, n if gate is None else gate, sr)
        y = np.tanh(x * drive * 1.25) * env
        return _lp(_lp(y, tone * 0.75), tone * 1.5)
    env = _adsr(n, sr, 0.002, 0.25, 0.75, 0.03, gate)
    y = np.tanh(x * drive) * env
    return _lp(_lp(y, tone), tone * 1.6)


def bass_note(f, n, sr, mute, gate=None):
    x = _saw(f, n, sr) * 0.6 + _pulse(f, n, sr, 0.3) * 0.4
    if mute:
        env = _exp_env(n, sr, 0.09)
        _gate(env, n if gate is None else gate, sr)
    else:
        env = _adsr(n, sr, 0.003, 0.2, 0.8, 0.03, gate)
    y = np.tanh(x * 2.2) * env
    return _lp(y, 0.09)


def lead_note(f, n, sr, gate, vib=True, tone="lead"):
    t = np.arange(n) / sr
    ff = np.full(n, f, np.float32)
    if vib and gate > 0.22 * sr:
        depth = np.clip((t - 0.16) / 0.2, 0, 1) * 0.022
        ff = f * (1 + depth * np.sin(2 * np.pi * 5.6 * t))
    # лёгкий «подтяг» в начале ноты, как при бенде
    ff[:int(0.025 * sr)] *= np.linspace(0.985, 1, int(0.025 * sr))
    if tone == "clean":
        x = _pulse(ff, n, sr, 0.5) * 0.5 + _saw(ff, n, sr) * 0.3
        y = np.tanh(x * 1.4) * _adsr(n, sr, 0.004, 0.3, 0.5, 0.06, gate)
        return _lp(y, 0.3)
    x = _pulse(ff, n, sr, 0.25) * 0.55 + _saw(ff * 1.002, n, sr) * 0.45
    y = np.tanh(x * 5.0) * _adsr(n, sr, 0.004, 0.15, 0.85, 0.05, gate)
    return _lp(y, 0.36)


# ---------------------------------------------------------------------------
# Разбор партий
# ---------------------------------------------------------------------------
def _tokens(s):
    return s.split()


def parse_rhythm(s):
    """-> список (step, length, note, mute)"""
    toks = _tokens(s)
    events = []
    cur = None
    for i, tk in enumerate(toks):
        if tk == "-":
            if cur is not None:
                cur[1] += 1
            continue
        if cur is not None:
            events.append(tuple(cur))
            cur = None
        if tk == ".":
            continue
        open_ = tk.endswith("!")
        nm = tk.rstrip("!")
        cur = [i, 1, nm, not open_]
    if cur is not None:
        events.append(tuple(cur))
    return events, len(toks)


def parse_lead(s):
    return parse_rhythm(s)


# ---------------------------------------------------------------------------
# Рендер трека
# ---------------------------------------------------------------------------
def keys_note(f, n, sr, gate):
    """Синт-«брасс»: три расстроенные пилы + суб-пульс; яркая атака, тёплое продолжение."""
    x = (_saw(f * 0.994, n, sr, 0.1) + _saw(f, n, sr, 0.5) + _saw(f * 1.006, n, sr, 0.8)) / 3
    x += _pulse(f / 2, n, sr, 0.5) * 0.18
    x = np.tanh(x * 1.4)
    e1 = _exp_env(n, sr, 0.14)
    y = _lp(x, 0.55) * e1 + _lp(x, 0.22) * (1 - e1)
    return y * _adsr(n, sr, 0.008, 0.2, 0.8, 0.08, gate)


def pad_chord(fs, n, sr, gate):
    """Струнный/органный пэд: аккорд из расстроенных пил, медленная атака."""
    x = np.zeros(n, np.float32)
    for i, f in enumerate(fs):
        x += _saw(f * 0.997, n, sr, 0.13 * i) + _saw(f * 1.003, n, sr, 0.37 * i + 0.2)
    x /= max(1, len(fs)) * 2
    return _lp(_lp(x, 0.2), 0.3) * _adsr(n, sr, 0.06, 0.3, 0.85, 0.25, gate)


def choir_chord(fs, n, sr, gate):
    """«Хор» — гласная «а-а»: гармоники с вибрато + полосовой «формант»."""
    t = np.arange(n) / sr
    x = np.zeros(n, np.float32)
    rng = np.random.default_rng(len(fs) * 13 + n % 97)
    for f in fs:
        for det in (0.996, 1.004):
            ff = f * det * (1 + 0.006 * np.sin(2 * np.pi * (5.0 + rng.random()) * t + rng.random() * 6))
            ph = np.cumsum(ff / sr)
            x += (np.sin(2 * np.pi * ph) + 0.55 * np.sin(4 * np.pi * ph) + 0.35 * np.sin(6 * np.pi * ph)
                  + 0.2 * np.sin(8 * np.pi * ph)).astype(np.float32)
    x /= max(1, len(fs)) * 2
    y = _hp(_lp(x, 0.3), 0.05)
    return y * _adsr(n, sr, 0.12, 0.4, 0.9, 0.3, gate)


# ---------------------------------------------------------------------------
# Аккорды, мелодии, гармония
# ---------------------------------------------------------------------------
def midi(name):
    if name[1:2] == "#":
        n, o = name[:2], int(name[2:])
    else:
        n, o = name[:1], int(name[1:])
    return 69 + NOTE[n] + (o - 4) * 12


_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(m):
    return f"{_NAMES[m % 12]}{m // 12 - 1}"


def chord_freqs(name, octave=3, tr=0, choir=False):
    """«Am», «F», «F#m», «A#», «Bsus»… -> частоты голосов аккорда."""
    minor = name.endswith("m")
    sus = name.endswith("sus")
    root = name[:-3] if sus else (name[:-1] if minor else name)
    r = 60 + (octave - 4) * 12 + _NAMES.index(root) + tr
    ints = (0, 5, 7, 12) if sus else ((0, 3, 7, 12) if minor else (0, 4, 7, 12))
    if choir:
        ints = (7, 12, 15 if minor else 16, 19)
    return [440.0 * 2 ** ((r + i - 69) / 12) for i in ints]


def mel(s):
    """Компактная запись: «E5:2 G5:4 r:2 E2!:8 Am:16» -> токены по 1/16."""
    out = []
    for tk in s.split():
        if ":" in tk:
            nm, k = tk.rsplit(":", 1)
            k = int(k)
        else:
            nm, k = tk, 1
        if nm == "r":
            out += ["."] * k
        else:
            out += [nm] + ["-"] * (k - 1)
    return " ".join(out)


def harm(line, scale, down=2):
    """Гармонизация терцией (вниз на 2 ступени лада) — «вторая гитара»."""
    pcs = [_NAMES.index(n) for n in scale]
    out = []
    for tk in line.split():
        if tk in ("-", "."):
            out.append(tk)
            continue
        m = midi(tk)
        pc = m % 12
        if pc in pcs:
            i = pcs.index(pc)
            j = i - down
            tgt = pcs[j % len(pcs)]
            d = (pc - tgt) % 12
            out.append(note_name(m - d))
        else:
            out.append(note_name(m - 3))
    return " ".join(out)


# ---------------------------------------------------------------------------
# Рендер трека
# ---------------------------------------------------------------------------
def render(song, sr, only=None):
    """only — набор партий для отладки баланса: gtr, bass, lead, keys, pad, choir, drums."""
    step = 60.0 / song["bpm"] / 4
    S = lambda k: int(round(k * step * sr))  # noqa: E731
    sections = song["sections"]
    order = song["order"]
    total_steps = sum(sections[n]["steps"] for n in order)
    tail = int(2.5 * sr)
    N = S(total_steps) + tail
    L = np.zeros(N, np.float32)
    R = np.zeros(N, np.float32)
    kit = Kit(sr)
    drive = song.get("drive", 9.0)
    tone = song.get("tone", 0.55)
    lead_tone = song.get("lead_tone", "lead")
    dg = song.get("drum_gain", 0.8)
    mixg = dict(gtr=1.0, bass=0.55, lead=0.3, lead2=0.2, keys=1.15, pad=1.4, choir=1.3)
    mixg.update(song.get("mix", {}))
    off2 = int(0.006 * sr)
    want = (lambda k: not only or k in only)  # noqa: E731
    pos = 0
    seed = 1
    cache = {}

    def add(w, a, gl, gr):
        if a >= N:
            return
        m = min(len(w), N - a)
        L[a:a + m] += w[:m] * gl
        R[a:a + m] += w[:m] * gr

    for name in order:
        sec = sections[name]
        base = S(pos)
        tr = sec.get("tr", 0)
        kf = 2 ** (tr / 12)
        attacks = set()
        if sec.get("gtr"):
            ev, _ = parse_rhythm(sec["gtr"])
            for st, ln, nm, mute in ev:
                attacks.add(st)
                f = freq(nm) * kf
                n = S(ln) + int(0.05 * sr)
                gate = S(ln) - int(0.004 * sr) if mute else S(ln)
                a = base + S(st)
                if want("gtr"):
                    for ch in (0, 1):
                        key = ("g", nm, tr, ln, mute, ch)
                        w = cache.get(key)
                        if w is None:
                            w = cache[key] = guitar_note(f, n, sr, mute, seed + ch * 97, drive, tone, gate)
                        if ch == 0:
                            add(w, a, 0.95 * mixg["gtr"], 0)
                        else:
                            add(w, a + off2, 0, 0.9 * mixg["gtr"])
                if want("bass"):
                    key = ("b", nm, tr, ln, mute)
                    b = cache.get(key)
                    if b is None:
                        b = cache[key] = bass_note(f / 2, n, sr, mute, gate)
                    add(b, a, mixg["bass"], mixg["bass"])
            seed += 1
        # мелодические партии
        for part, pan in (("lead", (1.0, 1.0)), ("lead2", (0.7, 1.0)), ("keys", (1.0, 0.85))):
            line = sec.get(part)
            if part == "lead2" and line == "auto" and sec.get("lead"):
                line = harm(sec["lead"], song["scale"])
            if not line or line == "auto" or not want(part if part != "lead2" else "lead"):
                continue
            ev, _ = parse_lead(line)
            for st, ln, nm, _m in ev:
                f = freq(nm) * kf
                n = S(ln) + int(0.1 * sr)
                if part == "keys":
                    w = keys_note(f, n, sr, S(ln)) * mixg["keys"]
                else:
                    w = lead_note(f, n, sr, S(ln), tone=lead_tone) * mixg[part]
                a = base + S(st)
                add(w, a, *pan)
                d = S(3)
                for k, (gl, gr) in enumerate(((0.26, 0.1), (0.08, 0.2))):
                    add(w, a + d * (k + 1), gl * pan[0], gr * pan[1])
        # аккордовые подложки
        for part, fn, octv in (("pad", pad_chord, 3), ("choir", choir_chord, 4)):
            line = sec.get(part)
            if not line or not want(part):
                continue
            ev, _ = parse_rhythm(line)
            for st, ln, nm, _m in ev:
                nm = nm.rstrip("!")
                key = (part, nm, tr, ln)
                w = cache.get(key)
                if w is None:
                    fs = chord_freqs(nm, octv, tr, choir=(part == "choir"))
                    w = cache[key] = fn(fs, S(ln) + int(0.3 * sr), sr, S(ln))
                add(w, base + S(st), 0.9 * mixg[part], 1.0 * mixg[part])
        # барабаны
        dr = sec.get("drums")
        if dr and want("drums"):
            bars = sec["steps"] // 16
            pats = dr if isinstance(dr, list) else [dr] * bars
            for b in range(bars):
                p = song["drums"][pats[b % len(pats)]]
                for i in range(16):
                    st = b * 16 + i
                    a = base + S(st)
                    k = p.get("k", "")
                    if (i < len(k) and k[i] == "x") or (k == "G" and st in attacks):
                        add(kit.kick, a, 0.9 * dg, 0.9 * dg)
                    sn = p.get("s", "")
                    c = sn[i] if i < len(sn) else "."
                    if c in "xXg":
                        gg = {"x": (0.62, 0.66), "X": (0.75, 0.8), "g": (0.2, 0.22)}[c]
                        add(kit.snare, a, gg[0] * dg, gg[1] * dg)
                    h = p.get("h", "")
                    c = h[i] if i < len(h) else "."
                    if c == "x":
                        add(kit.hat, a, 0.35 * dg, 0.5 * dg)
                    elif c == "o":
                        add(kit.ohat, a, 0.35 * dg, 0.5 * dg)
                    cc = p.get("c", "")
                    c = cc[i] if i < len(cc) else "."
                    if c == "x":
                        add(kit.crash, a, 0.5 * dg, 0.42 * dg)
                    elif c == "y":
                        add(kit.china, a, 0.42 * dg, 0.5 * dg)
                    t = p.get("t", "")
                    c = t[i] if i < len(t) else "."
                    if c in "1234":
                        pan = {"1": (0.4, 0.7), "2": (0.55, 0.55), "3": (0.7, 0.4), "4": (0.7, 0.7)}[c]
                        add(kit.toms["t" + c], a, pan[0] * dg, pan[1] * dg)
                if b == 0 and sec.get("crash"):
                    add(kit.crash, base, 0.5 * dg, 0.5 * dg)
        pos += sec["steps"]
    end = S(total_steps)
    L[:tail] += L[end:end + tail]
    R[:tail] += R[end:end + tail]
    L, R = L[:end], R[:end]
    out = np.stack([L, R], axis=1)
    if only:
        return out.astype(np.float32)
    hold = song.get("crush_hold", 2)
    if hold > 1:
        out = np.repeat(out[::hold], hold, axis=0)[:len(out)]
    peak = np.percentile(np.abs(out), 99.7) + 1e-6
    out = out / peak * 0.8
    q = 2 ** (song.get("crush_bits", 8) - 1)
    out = np.round(out * q) / q
    out = np.clip(np.tanh(out * 1.15) / math.tanh(1.15), -1, 1)
    return out.astype(np.float32)


def section(gtr=None, steps=None, **parts):
    """Секция: длина берётся из гитары или из любой партии; проверяется согласованность."""
    lens = {k: len(v.split()) for k, v in dict(gtr=gtr, **parts).items()
            if isinstance(v, str) and v != "auto" and k not in ("drums",)}
    n = steps or (lens.get("gtr") or max(lens.values()))
    for k, v in lens.items():
        if v != n:
            raise ValueError(f"партия {k}: {v} шагов, секция: {n}")
    d = parts.get("drums")
    if isinstance(d, list) and len(d) != n // 16:
        raise ValueError(f"барабаны: {len(d)} тактов, нужно {n // 16}")
    out = dict(steps=n, gtr=gtr)
    out.update(parts)
    return out


def rep(s, k):
    return " ".join([s] * k)


def chug8(*roots):
    """Такт приглушённых восьмых на каждый корень (основа куплета)."""
    return " ".join(mel(f"{r}:2 " * 8) for r in roots)


def gallop(*roots):
    """Галоп «та-тата» на каждый корень."""
    return " ".join(mel(f"{r}:2 {r}:1 {r}:1 " * 4) for r in roots)


def picks8(*roots):
    """Открытые аккорды, перебор восьмыми — такт на корень."""
    return " ".join(mel(f"{r}!:2 " * 8) for r in roots)


def chords(*names, steps=16):
    return " ".join(mel(f"{c}:{steps}") for c in names)


DRUMS = {
    "rock":   dict(k="x.....x.x.......", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "rock2":  dict(k="x.....x.x.x.....", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "drive":  dict(k="x.x...x.x.x...x.", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "dbl":    dict(k="xxxxxxxxxxxxxxxx", s="....x.......x...", c="x...x...x...x..."),
    "dbl8":   dict(k="x.x.x.x.x.x.x.x.", s="....x.......x...", c="x.......x......."),
    "follow": dict(k="G", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "half":   dict(k="G", s="........X.......", c="x.......x......."),
    "march":  dict(k="x.......x.......", s="X.gg..g.X.gg..gg", h="x...x...x...x..."),
    "march2": dict(k="x.......x.......", s="X.gg..g.XgggXggg", t="4.......4......."),
    "timp":   dict(t="4.......4...4.4.", c="x..............."),
    "roll":   dict(k="x...x...x...x...", s="ggggggggxxxxXXXX", t="4..............."),
    "fill":   dict(k="x.......x.......", s="....x.x.xxXX....", t="............3322"),
    "fill2":  dict(k="x...x...x...x...", s="XxxXxxXx........", t="........11223333"),
    "gallop": dict(k="x.xxx.xxx.xxx.xx", s="....x.......x...", c="x.......x......."),
    "folk":   dict(k="x.....x...x.....", s="....x.......x...", h="x.xox.x.x.xox.x."),
}


def song(bpm, sections, order, scale, **kw):
    d = dict(bpm=bpm, sections=sections, order=order, scale=scale, drums=DRUMS)
    d.update(kw)
    return d


# ===========================================================================
# Композиции — оригинальные, в стиле эпического пауэр-метала.
# Ориентиры по темпу (SongBPM): быстрые гимны ~156–176 BPM, марши ~127 BPM,
# лёгкие рок-номера ~106 BPM. Мелодии и риффы — собственные.
# ===========================================================================

# ---- «Огненный рубеж» — бой, 172 BPM, ми-минор; финальный припев на тон выше ----
_E_hook = mel("E5:2 F#5:2 G5:4 F#5:2 E5:2 D5:2 B4:2 "
              "C5:2 D5:2 E5:4 D5:2 B4:2 G4:2 A4:2 "
              "E5:2 F#5:2 G5:4 A5:2 G5:2 F#5:2 D5:2 "
              "E5:12 D5:2 F#5:2")
_E_verse_g = (mel("E2:2 E2:2 E2:2 E2:2 E2:2 E2:2 G2!:2 A2!:2") + " " +
              mel("C2:2 C2:2 C2:2 C2:2 C2:2 C2:2 D2!:4") + " " +
              mel("E2:2 E2:2 E2:2 E2:2 E2:2 E2:2 G2!:2 A2!:2") + " " +
              mel("A2!:8 B2!:8"))
_E_verse_k = mel("r:8 B4:2 C5:2 B4:2 G4:2 A4:12 r:4 r:8 B4:2 C5:2 D5:2 E5:2 D5:8 D#5:8")
_E_ch_prog = ("Em", "C", "G", "D", "Em", "C", "G", "B")
_E_ch_mel = mel("B4:4 E5:4 G5:4 F#5:2 E5:2 "
                "E5:6 D5:2 C5:4 B4:4 "
                "D5:4 G5:4 B5:4 A5:2 G5:2 "
                "A5:8 F#5:4 D5:4 "
                "B4:4 E5:4 G5:4 A5:2 B5:2 "
                "C6:6 B5:2 A5:4 G5:4 "
                "B5:4 A5:4 G5:4 F#5:4 "
                "F#5:8 D#5:8")
_E_solo = mel("A4:1 C5:1 E5:1 A5:1 G5:1 E5:1 C5:1 A4:1 C5:1 E5:1 A5:1 C6:1 B5:1 A5:1 E5:1 C5:1 "
              "F4:1 A4:1 C5:1 F5:1 E5:1 C5:1 A4:1 F4:1 A4:1 C5:1 F5:1 A5:1 G5:1 F5:1 C5:1 A4:1 "
              "E5:1 G5:1 C6:1 G5:1 E5:1 C5:1 G4:1 C5:1 E5:2 G5:2 C6:4 "
              "B5:2 A5:2 G5:2 D5:2 G5:4 B5:4 "
              "A5:4 G5:2 E5:2 C6:4 B5:2 A5:2 "
              "A5:4 G5:2 F5:2 C6:4 A5:2 F5:2 "
              "G5:2 E5:2 C5:2 E5:2 G5:2 C6:2 E6:4 "
              "D#6:8 F#5:4 B5:4")
SCALE_E = ["E", "F#", "G", "A", "B", "C", "D"]
BATTLE = song(172, dict(
    intro=section(picks8("E2", "C2", "G2", "D2"), keys=_E_hook, pad=chords("Em", "C", "G", "D"),
                  drums=["timp", "march2", "roll", "fill"]),
    verse=section(_E_verse_g + " " + _E_verse_g, keys=_E_verse_k + " " + _E_verse_k,
                  drums=["follow", "follow", "follow", "fill", "follow", "follow", "follow", "fill2"], crash=True),
    pre=section(picks8("C2", "D2", "A2", "B2"), pad=chords("C", "D", "Am", "B"),
                drums=["march", "march", "march2", "roll"]),
    chorus=section(picks8(*[c.rstrip("m")[0] + "2" if c != "B" else "B1" for c in _E_ch_prog]),
                   lead=_E_ch_mel, keys=_E_ch_mel, choir=chords(*_E_ch_prog),
                   drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    hook=section(chug8("E2", "C2", "G2", "D2"), keys=_E_hook, pad=chords("Em", "C", "G", "D"),
                 drums=["dbl8", "dbl8", "dbl8", "fill"], crash=True),
    solo=section(picks8("A2", "F2", "C2", "G2", "A2", "F2", "C2", "B1"), lead=_E_solo, lead2="auto",
                 pad=chords("Am", "F", "C", "G", "Am", "F", "C", "B"),
                 drums=["dbl8", "dbl8", "dbl8", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    final=section(picks8(*[c.rstrip("m")[0] + "2" if c != "B" else "B1" for c in _E_ch_prog]),
                  lead=_E_ch_mel, lead2="auto", keys=_E_ch_mel, choir=chords(*_E_ch_prog),
                  drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True, tr=2),
    outro=section(picks8("F#2", "D2", "A2", "E2"), keys=_E_hook, pad=chords("F#m", "D", "A", "E"),
                  drums=["dbl8", "dbl8", "march2", "roll"], crash=True),
), ["intro", "verse", "pre", "chorus", "hook", "solo", "final", "outro"], SCALE_E, drive=8.5, tone=0.56)
# outro уже звучит в новой тональности (на тон выше) — сыгран аккордами F#m D A E,
# keys там транспонируем отдельно:
BATTLE["sections"]["outro"]["tr"] = 2
BATTLE["sections"]["outro"]["gtr"] = picks8("E2", "C2", "G2", "D2")
BATTLE["sections"]["outro"]["pad"] = chords("Em", "C", "G", "D")

# ---- «Стальная лавина» — бой, 156 BPM, ре-минор; тяжёлый марш-галоп ----
_D_riff = (mel("D2:2 D2:2 D2:2 D2:2 F2!:4 D2:2 D2:2") + " " + mel("D2:2 D2:2 D2:2 D2:2 G2!:4 F2!:4") + " " +
           mel("D2:2 D2:2 D2:2 D2:2 F2!:4 D2:2 D2:2") + " " + mel("A#1!:8 C2!:8"))
_D_hook = mel("A4:4 D5:4 F5:4 E5:2 D5:2 C5:4 A4:4 F4:4 G4:4 "
              "A4:4 D5:4 F5:4 G5:2 F5:2 E5:8 C5:8")
_D_prog = ("Dm", "A#", "F", "C", "Dm", "A#", "C", "A")
_D_ch = mel("D5:6 E5:2 F5:4 A5:4 "
            "A#5:6 A5:2 F5:4 D5:4 "
            "C5:6 D5:2 F5:4 A5:4 "
            "G5:8 E5:4 C5:4 "
            "D5:6 E5:2 F5:4 A5:4 "
            "A#5:6 C6:2 D6:4 A#5:4 "
            "C6:6 A#5:2 A5:4 G5:4 "
            "A5:8 C#5:8")
_D_brk = (mel("D2:3 D2:3 D2:2 r:4 D#2!:4") + " " + mel("D2:3 D2:3 D2:2 D2:2 D2:2 G#1!:4")) + " "
_D_brk = _D_brk + _D_brk.strip()
SCALE_D = ["D", "E", "F", "G", "A", "A#", "C"]
BATTLE_B = song(156, dict(
    intro=section(chug8("D2", "A#1", "F2", "C2"), keys=_D_hook, pad=chords("Dm", "A#", "F", "C"),
                  drums=["march", "march", "march2", "fill"], crash=True),
    verse=section(gallop("D2", "D2", "A#1", "C2") + " " + _D_riff,
                  keys=mel("r:16 r:8 A4:4 C5:4 D5:16 r:16 r:64"),
                  drums=["gallop", "gallop", "gallop", "fill", "follow", "follow", "follow", "fill2"], crash=True),
    chorus=section(picks8("D2", "A#1", "F2", "C2", "D2", "A#1", "C2", "A1"), lead=_D_ch, keys=_D_ch,
                   choir=chords(*_D_prog),
                   drums=["dbl8", "dbl8", "dbl8", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    brk=section(_D_brk, pad=chords("Dm", "Dm", "Dm", "G#"), drums=["half", "half", "half", "roll"], crash=True),
    hook=section(chug8("D2", "A#1", "F2", "C2"), keys=_D_hook, lead=_D_hook, lead2="auto",
                 drums=["dbl8", "dbl8", "dbl8", "fill2"], crash=True),
    final=section(picks8("D2", "A#1", "F2", "C2", "D2", "A#1", "C2", "A1"), lead=_D_ch, lead2="auto", keys=_D_ch,
                  choir=chords(*_D_prog), tr=1,
                  drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
), ["intro", "verse", "chorus", "brk", "hook", "final"], SCALE_D, drive=9.0, tone=0.55)

# ---- «Последний рубеж» — босс, 138 BPM, до-минор (гармонический), орган + хор ----
_C_organ = mel("C5:4 D#5:4 G5:4 F5:2 D#5:2 D5:4 B4:4 G4:8 "
               "G#4:4 C5:4 D#5:4 F5:2 G5:2 G5:8 F5:4 D5:4")
_C_riff = (mel("C2:2 C2:1 C2:1 C2:2 C2:1 C2:1 D#2!:4 D2!:4") + " " +
           mel("C2:2 C2:1 C2:1 C2:2 C2:1 C2:1 G#1!:4 G1!:4"))
_C_prog = ("Cm", "G#", "D#", "A#", "Cm", "G#", "Fm", "G")
_C_ch = mel("G5:8 D#5:4 C5:4 "
            "G#5:8 G5:4 F5:4 "
            "G5:6 F5:2 D#5:4 D5:4 "
            "D5:8 A#4:8 "
            "G5:8 D#5:4 C5:4 "
            "C6:8 A#5:4 G#5:4 "
            "G#5:6 G5:2 F5:4 D#5:4 "
            "D5:8 B4:8")
SCALE_C = ["C", "D", "D#", "F", "G", "G#", "B"]
BOSS = song(138, dict(
    intro=section(steps=64, pad=chords("Cm", "G#", "Fm", "G"), keys=_C_organ,
                  drums=["timp", "timp", "march2", "roll"]),
    riff=section(rep(_C_riff, 4), keys=mel("r:64") + " " + _C_organ,
                 drums=["gallop", "gallop", "gallop", "fill", "gallop", "gallop", "gallop", "fill2"], crash=True),
    chorus=section(picks8("C2", "G#1", "D#2", "A#1", "C2", "G#1", "F2", "G1"), lead=_C_ch, keys=_C_ch,
                   choir=chords(*_C_prog), pad=chords(*_C_prog),
                   drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    brk=section(rep(mel("C2:3 C2:3 C2:2 r:2 C2:2 C#2!:4"), 4), choir=chords("Cm", "Cm", "C#", "G"),
                drums=["half", "half", "half", "roll"], crash=True),
    solo=section(picks8("G#1", "A#1", "G1", "C2", "G#1", "A#1", "G1", "G1"),
                 lead=mel("C5:1 D#5:1 G5:1 C6:1 G5:1 D#5:1 C5:1 G4:1 G#4:1 C5:1 D#5:1 G#5:1 D#5:1 C5:1 G#4:1 D#4:1 "
                          "D5:1 F5:1 A#5:1 D6:1 A#5:1 F5:1 D5:1 A#4:1 B4:1 D5:1 F5:1 G5:1 F5:1 D5:1 B4:1 G4:1 "
                          "D#5:4 D5:2 C5:2 B4:4 C5:2 D5:2 "
                          "G5:8 D5:4 B4:4 "
                          "G#5:4 G5:2 F5:2 D#5:4 F5:2 G5:2 "
                          "A#5:4 G#5:2 G5:2 F5:4 D#5:2 F5:2 "
                          "G5:6 G#5:2 G5:4 F5:4 "
                          "B5:8 D6:8"), lead2="auto", pad=chords("G#", "A#", "G", "Cm", "G#", "A#", "G", "G"),
                 drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    final=section(picks8("C2", "G#1", "D#2", "A#1", "C2", "G#1", "F2", "G1"), lead=_C_ch, lead2="auto",
                  keys=_C_ch, choir=chords(*_C_prog), pad=chords(*_C_prog), tr=1,
                  drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
), ["intro", "riff", "chorus", "brk", "solo", "final"], SCALE_C, drive=10.0, tone=0.52,
    mix=dict(choir=1.5, pad=1.3))

# ---- «Позывной» — меню, 127 BPM, соль-мажор; гимн-марш ----
_G_prog = ("G", "D", "Em", "C", "G", "D", "C", "D")
_G_theme = mel("D5:4 G5:4 G5:2 A5:2 B5:4 "
               "A5:6 G5:2 F#5:4 D5:4 "
               "E5:4 G5:4 B5:4 A5:2 G5:2 "
               "E5:8 C5:4 E5:4 "
               "D5:4 G5:4 G5:2 A5:2 B5:4 "
               "A5:6 B5:2 C6:4 A5:4 "
               "G5:4 E5:4 C5:4 E5:4 "
               "D5:8 F#5:8")
_G_verse = mel("B4:4 D5:4 G5:8 F#5:8 D5:8 E5:4 G5:4 B5:4 A5:4 G5:16")
MENU = song(127, dict(
    intro=section(steps=64, pad=chords("G", "Em", "C", "D"), keys=mel("D5:16 B4:16 C5:8 E5:8 D5:8 F#5:8"),
                  drums=["march", "march", "march", "roll"]),
    verse=section(chug8("G2", "D2", "E2", "C2", "G2", "D2", "C2", "D2"), keys=_G_verse + " " + mel("r:64"),
                  pad=chords(*_G_prog), drums=["rock", "rock", "rock", "fill", "rock", "rock", "rock2", "fill2"],
                  crash=True),
    chorus=section(picks8("G2", "D2", "E2", "C2", "G2", "D2", "C2", "D2"), lead=_G_theme, keys=_G_theme,
                   choir=chords(*_G_prog),
                   drums=["drive", "drive", "drive", "fill", "dbl8", "dbl8", "dbl8", "fill2"], crash=True),
    final=section(picks8("G2", "D2", "E2", "C2", "G2", "D2", "C2", "D2"), lead=_G_theme, lead2="auto",
                  keys=_G_theme, choir=chords(*_G_prog), tr=2,
                  drums=["dbl8", "dbl8", "dbl8", "fill", "dbl", "dbl", "dbl", "roll"], crash=True),
), ["intro", "verse", "chorus", "final"], ["G", "A", "B", "C", "D", "E", "F#"], drive=8.0, tone=0.58)

# ---- «Аэродром» — ангар, 106 BPM, ля-мажор; бодрый фолк-рок ----
_A_prog = ("A", "E", "F#m", "D", "A", "E", "D", "E")
_A_folk = mel("E5:2 C#5:2 E5:2 A5:2 G#5:2 F#5:2 E5:4 "
              "B4:2 E5:2 G#5:2 B5:2 A5:2 G#5:2 E5:4 "
              "C#5:2 F#5:2 A5:2 F#5:2 E5:2 C#5:2 A4:4 "
              "D5:2 F#5:2 A5:2 F#5:2 E5:8 "
              "E5:2 C#5:2 E5:2 A5:2 G#5:2 F#5:2 E5:4 "
              "B4:2 E5:2 G#5:2 B5:2 A5:2 B5:2 C#6:4 "
              "D6:2 C#6:2 B5:2 A5:2 F#5:2 A5:2 D5:4 "
              "E5:8 G#5:8")
HANGAR = song(106, dict(
    a=section(chug8("A2", "E2", "F#2", "D2", "A2", "E2", "D2", "E2"), keys=_A_folk, pad=chords(*_A_prog),
              drums=["folk", "folk", "folk", "fill", "folk", "folk", "folk", "fill2"], crash=True),
    b=section(picks8("D2", "E2", "C#2", "F#2", "D2", "E2", "A2", "E2"),
              lead=mel("F#5:8 E5:4 D5:4 E5:8 G#5:8 C#5:8 E5:4 F#5:4 A5:16 "
                       "F#5:8 A5:4 B5:4 G#5:8 E5:8 A5:12 C#6:4 B5:16"), lead2="auto",
              pad=chords("D", "E", "C#m", "F#m", "D", "E", "A", "E"),
              drums=["rock", "rock", "rock", "fill", "rock2", "rock2", "dbl8", "fill2"], crash=True),
), ["a", "b", "a"], ["A", "B", "C#", "D", "E", "F#", "G#"], drive=6.0, tone=0.6, mix=dict(keys=1.2))

SONGS = {"battle": BATTLE, "battle_b": BATTLE_B, "boss": BOSS, "menu": MENU, "hangar": HANGAR}
TITLES = {"battle": "Огненный рубеж", "battle_b": "Стальная лавина", "boss": "Последний рубеж",
          "menu": "Позывной", "hangar": "Аэродром"}
