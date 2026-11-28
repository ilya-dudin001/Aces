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
        for name, f0 in (("t1", 210), ("t2", 160), ("t3", 115)):
            n = int(0.35 * sr)
            t = np.arange(n) / sr
            ph = np.cumsum((f0 * (1 + 0.5 * np.exp(-t / 0.04))) / sr)
            self.toms[name] = (np.tanh(np.sin(2 * np.pi * ph) * 1.5) * _exp_env(n, sr, 0.14) * 0.8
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
def render(song, sr, only=None):
    """only — набор партий для отладки баланса: {"gtr", "bass", "lead", "drums"}."""
    step = 60.0 / song["bpm"] / 4
    S = lambda k: int(round(k * step * sr))  # noqa: E731
    sections = song["sections"]
    order = song["order"]
    total_steps = sum(sections[n]["steps"] for n in order)
    tail = int(2.0 * sr)
    N = S(total_steps) + tail
    L = np.zeros(N, np.float32)
    R = np.zeros(N, np.float32)
    kit = Kit(sr)
    drive = song.get("drive", 9.0)
    tone = song.get("tone", 0.55)
    lead_tone = song.get("lead_tone", "lead")
    dg = song.get("drum_gain", 0.8)
    swing_off = int(0.006 * sr)  # двойная запись гитар: правая чуть позже
    pos = 0
    seed = 1
    gtr_cache = {}
    for name in order:
        sec = sections[name]
        base = S(pos)
        # ритм-гитара + бас
        attacks = set()
        if sec.get("gtr"):
            ev, _ = parse_rhythm(sec["gtr"])
            for st, ln, nm, mute in ev:
                attacks.add(st)
                f = freq(nm)
                n = S(ln) + int(0.05 * sr)
                gate = S(ln) - int(0.004 * sr) if mute else S(ln)
                for ch, buf, off in (((0, L, 0), (1, R, swing_off)) if not only or "gtr" in only else ()):
                    key = (nm, ln, mute, ch)
                    w = gtr_cache.get(key)
                    if w is None:
                        w = guitar_note(f, n, sr, mute, seed + ch * 97, drive, tone, gate)
                        gtr_cache[key] = w
                    a = base + S(st) + off
                    buf[a:a + len(w)] += w[:N - a] * (0.95 if ch == 0 else 0.9)
                if only and "bass" not in only:
                    continue
                b = bass_note(f / 2, n, sr, mute, gate)
                a = base + S(st)
                L[a:a + len(b)] += b[:N - a] * 0.55
                R[a:a + len(b)] += b[:N - a] * 0.55
            seed += 1
        # лид (центр + эхо в стороны)
        if sec.get("lead") and (not only or "lead" in only):
            ev, _ = parse_lead(sec["lead"])
            for st, ln, nm, _m in ev:
                f = freq(nm)
                n = S(ln) + int(0.08 * sr)
                w = lead_note(f, n, sr, S(ln), tone=lead_tone) * song.get("lead_vol", 0.42)
                a = base + S(st)
                L[a:a + len(w)] += w[:N - a]
                R[a:a + len(w)] += w[:N - a]
                d = S(3)
                for k, (gl, gr) in enumerate(((0.28, 0.12), (0.1, 0.22))):
                    aa = a + d * (k + 1)
                    if aa < N:
                        L[aa:aa + len(w)] += w[:N - aa] * gl
                        R[aa:aa + len(w)] += w[:N - aa] * gr
        # барабаны
        dr = sec.get("drums")
        if dr and (not only or "drums" in only):
            bars = sec["steps"] // 16
            pats = dr if isinstance(dr, list) else [dr] * bars
            for b in range(bars):
                p = song["drums"][pats[b % len(pats)]]
                for i in range(16):
                    st = b * 16 + i
                    a = base + S(st)

                    def hit(sm, gl=1.0, gr=1.0):
                        m = min(len(sm), N - a)
                        L[a:a + m] += sm[:m] * gl * dg
                        R[a:a + m] += sm[:m] * gr * dg
                    k = p.get("k", "")
                    if (i < len(k) and k[i] == "x") or (k == "G" and st in attacks):
                        hit(kit.kick, 0.9, 0.9)
                    s = p.get("s", "")
                    if i < len(s) and s[i] in "xX":
                        hit(kit.snare, 0.62 if s[i] == "x" else 0.75, 0.66 if s[i] == "x" else 0.8)
                    h = p.get("h", "")
                    if i < len(h) and h[i] == "x":
                        hit(kit.hat, 0.35, 0.5)
                    elif i < len(h) and h[i] == "o":
                        hit(kit.ohat, 0.35, 0.5)
                    c = p.get("c", "")
                    if i < len(c) and c[i] == "x":
                        hit(kit.crash, 0.5, 0.42)
                    elif i < len(c) and c[i] == "y":
                        hit(kit.china, 0.42, 0.5)
                    t = p.get("t", "")
                    if i < len(t) and t[i] in "123":
                        tm = kit.toms["t" + t[i]]
                        pan = {"1": (0.4, 0.7), "2": (0.55, 0.55), "3": (0.7, 0.4)}[t[i]]
                        hit(tm, *pan)
                if b == 0 and sec.get("crash"):
                    a = base + S(b * 16)
                    m = min(len(kit.crash), N - a)
                    L[a:a + m] += kit.crash[:m] * 0.5
                    R[a:a + m] += kit.crash[:m] * 0.5
        pos += sec["steps"]
    # бесшовная петля: хвост в начало
    end = S(total_steps)
    L[:tail] += L[end:end + tail]
    R[:tail] += R[end:end + tail]
    L, R = L[:end], R[:end]
    out = np.stack([L, R], axis=1)
    # bitcrush: «сэмпл-холд» до ~11 кГц и 8 бит — фирменная зернистость
    hold = song.get("crush_hold", 2)
    if hold > 1:
        out = np.repeat(out[::hold], hold, axis=0)[:len(out)]
    if only:
        return out.astype(np.float32)
    peak = np.percentile(np.abs(out), 99.7) + 1e-6
    out = out / peak * 0.8
    bits = song.get("crush_bits", 8)
    q = 2 ** (bits - 1)
    out = np.round(out * q) / q
    out = np.clip(np.tanh(out * 1.15) / math.tanh(1.15), -1, 1)
    return out.astype(np.float32)


# ---------------------------------------------------------------------------
# Композиции
# ---------------------------------------------------------------------------
def bar(*toks):
    return " ".join(toks)


def rep(s, k):
    return " ".join([s] * k)


def hold(note, steps, open_=True):
    return " ".join([note + ("!" if open_ else "")] + ["-"] * (steps - 1))


def chords8(*roots):
    """Открытые аккорды, перебор восьмыми — по одному такту на аккорд."""
    return " ".join(rep(r + "! -", 8) for r in roots)


DRUMS_METAL = {
    "beat":   dict(k="x.....x.x.x.....", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "drive":  dict(k="x.x...x.x.x...x.", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "chorus": dict(k="x.x.x.x.x.x.x.x.", s="....x.......x...", c="x.......x......."),
    "dbl":    dict(k="xxxxxxxxxxxxxxxx", s="....x.......x...", c="x...x...x...x..."),
    "follow": dict(k="G", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "half":   dict(k="G", s="........X.......", c="y.......y......."),
    "half2":  dict(k="G", s="........X.......", h="o...o...o...o..."),
    "fill":   dict(k="x.......x.......", s="....x.x.xxXX....", t="............3322"),
    "fill2":  dict(k="x...x...x...x...", s="XxxXxxXx........", t="........11223333"),
    "intro":  dict(k="x...............", c="x..............."),
    "punk":   dict(k="x.x...x.x.x...x.", s="....x.......x...", h="xxxxxxxxxxxxxxxx"),
    "groove": dict(k="x......xx.x.....", s="....x.......x...", h="x.xox.x.x.xox.x."),
    "soft":   dict(k="x.........x.....", s="....x.......x...", h="x.x.x.x.x.x.x.x."),
    "ride":   dict(k="x.....x...x.....", s="....x.......x..x", h="x.x.x.x.x.x.x.x."),
}


def _sec(steps, gtr=None, lead=None, drums=None, crash=False):
    """Длина секции берётся из партии гитары (steps — ожидаемое значение для подсказки)."""
    if gtr:
        steps = len(gtr.split())
    if lead and len(lead.split()) != steps:
        raise ValueError(f"лид: {len(lead.split())} шагов, гитара: {steps}")
    if isinstance(drums, list) and len(drums) != steps // 16:
        raise ValueError(f"барабаны: {len(drums)} тактов, нужно {steps // 16}")
    return dict(steps=steps, gtr=gtr, lead=lead, drums=drums, crash=crash)


# ---- «Стальной шторм» — бой: металкор, 170 BPM, ре-минор (drop D) ----
_vA = (bar("D2", ".", "D2", "D2", ".", "D2", "D2", ".", "D2", "D2", ".", "D2", "F2!", "-", "G2!", "-") + " " +
       bar("D2", ".", "D2", "D2", ".", "D2", "D2", ".", "D2", "D2", ".", "D2", "A#2!", "-", "A2!", "-"))
_vB = (bar("D2", ".", "D2", "D2", ".", "D2", "D2", ".", "D2", "D2", ".", "D2", "F2!", "-", "G2!", "-") + " " +
       bar("D2", ".", "D2", "D2", ".", "D2", "D2", ".", "C3!", "-", "-", "-", "A#2!", "-", "A2!", "-"))
_chA = chords8("D2", "A#1", "F2", "C2")
_chB = chords8("D2", "A#1", "G2", "A2")
_ldA = (bar("A4", "-", "-", "-", "A4", "-", "G4", "-", "F4", "-", "-", "-", "E4", "-", "D4", "-") + " " +
        bar("F4", "-", "-", "-", "-", "-", "-", "-", "G4", "-", "A4", "-", "A#4", "-", "A4", "-") + " " +
        bar("C5", "-", "-", "-", "C5", "-", "A#4", "-", "A4", "-", "-", "-", "G4", "-", "F4", "-") + " " +
        bar("E4", "-", "-", "-", "-", "-", "-", "-", "G4", "-", "-", "-", "A4", "-", "-", "-"))
_ldB = (bar("A4", "-", "-", "-", "A4", "-", "G4", "-", "F4", "-", "-", "-", "E4", "-", "D4", "-") + " " +
        bar("F4", "-", "-", "-", "-", "-", "-", "-", "G4", "-", "A4", "-", "A#4", "-", "C5", "-") + " " +
        bar("D5", "-", "-", "-", "C5", "-", "A#4", "-", "A4", "-", "-", "-", "G4", "-", "A4", "-") + " " +
        bar("D5", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", ".", ".", ".", "."))
_solo = (bar("D5", "F5", "A5", "D6", "C#6", "A5", "F5", "D5", "A#4", "D5", "F5", "A#5", "A5", "F5", "D5", "A#4") + " " +
         bar("F4", "A4", "C5", "F5", "E5", "C5", "A4", "F4", "C5", "E5", "G5", "C6", "A#5", "G5", "E5", "C5") + " " +
         bar("D5", "E5", "F5", "G5", "A5", "-", "A#5", "A5", "G5", "-", "F5", "E5", "F5", "-", "D5", "-") + " " +
         bar("E5", "-", "C#5", "-", "A4", "-", "C#5", "E5", "A5", "-", "-", "-", "G5", "-", "E5", "-"))
_brk = (bar("D2", ".", ".", "D2", ".", ".", "D2", ".", "D2", "D2", ".", ".", "D#2!", "-", "-", "-") + " " +
        bar("D2", ".", ".", "D2", ".", ".", "D2", ".", "D2", "D2", ".", ".", "G#2!", "-", "C3!", "-"))
_pre = bar(hold("A#1", 8), hold("C2", 8)) + " " + bar(hold("D2", 8), hold("A1", 8))

BATTLE = dict(
    bpm=170, drive=9.5, tone=0.55, lead_vol=0.4, drums=DRUMS_METAL,
    sections=dict(
        intro=_sec(32, gtr=bar(hold("D2", 16)) + " " + bar(hold("A#1", 8), hold("C2", 8)),
                   lead=bar("D5", "-", "-", "-", "-", "-", "-", "-", "E5", "-", "F5", "-", "E5", "-", "C5", "-") + " " +
                   bar("D5", "-", "-", "-", "-", "-", "-", "-", ".", ".", ".", ".", ".", ".", ".", "."),
                   drums=["intro", "fill"], crash=True),
        verse=_sec(64, gtr=_vA + " " + _vB, drums=["follow", "follow", "follow", "fill2"], crash=True),
        pre=_sec(32, gtr=_pre, drums=["drive", "fill"]),
        chorus=_sec(64, gtr=_chA + " " + _chB, lead=_ldA + " " + _ldB,
                    drums=["chorus", "chorus", "chorus", "fill", "chorus", "chorus", "dbl", "fill2"], crash=True),
        brk=_sec(64, gtr=rep(_brk, 2), drums=["half", "half2", "half", "fill2"], crash=True),
        solo=_sec(64, gtr=_chA + " " + _chB, lead=_solo + " " + _solo.replace("C#6", "D6"),
                  drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    ),
    order=["intro", "verse", "pre", "chorus", "verse", "brk", "solo", "chorus"],
)

# ---- «Форсаж» — бой (вариант): скейт-панк / хард-рок, 184 BPM, ля-минор ----
_fv = (rep("A2! - A2! - A2! - A2! -", 1) + " " + rep("A2 A2 A2 A2", 1) + " " + "G2! - G2! - " +
       rep("F2! - F2! - F2! - F2! -", 1) + " " + "G2 G2 G2 G2 E2! - E2! -")
_fch = chords8("A2", "F2", "C3", "G2")
_fld = (bar("E5", "-", "-", "-", "E5", "-", "D5", "-", "C5", "-", "-", "-", "D5", "-", "E5", "-") + " " +
        bar("F5", "-", "-", "-", "E5", "-", "D5", "-", "C5", "-", "A4", "-", "-", "-", "-", "-") + " " +
        bar("G4", "-", "-", "-", "C5", "-", "-", "-", "E5", "-", "-", "-", "G5", "-", "F5", "-") + " " +
        bar("E5", "-", "-", "-", "-", "-", "D5", "-", "B4", "-", "-", "-", "-", "-", "-", "-"))
_fld2 = _fld.rsplit(" ", 16)[0] + " " + bar("E5", "-", "-", "-", "-", "-", "G5", "-", "A5", "-", "-", "-", "-", "-",
                                             "-", "-")
_friff = (bar("A2", "A2", "C3!", "-", "A2", "A2", "D3!", "-", "A2", "A2", "D#3!", "-", "D3!", "-", "C3!", "-") + " " +
          bar("A2", "A2", "C3!", "-", "A2", "A2", "D3!", "-", "G2!", "-", "-", "-", "E2!", "-", "-", "-"))
BATTLE_B = dict(
    bpm=184, drive=8.0, tone=0.58, lead_vol=0.42, drums=DRUMS_METAL,
    sections=dict(
        riff=_sec(32, gtr=_friff, drums=["punk", "fill"], crash=True),
        verse=_sec(64, gtr=rep(_fv, 2), drums=["punk", "punk", "punk", "fill2"], crash=True),
        chorus=_sec(64, gtr=rep(_fch, 2), lead=_fld + " " + _fld2,
                    drums=["chorus", "chorus", "chorus", "fill", "chorus", "chorus", "dbl", "fill2"], crash=True),
        bridge=_sec(64, gtr=chords8("F2", "G2", "E2", "A2") + " " + chords8("F2", "G2", "G#2", "A2"),
                    lead=bar("C5", "-", "B4", "C5", "D5", "-", "C5", "D5", "E5", "-", "-", "-", "D5", "-", "C5", "-") + " " +
                    bar("D5", "-", "C5", "D5", "E5", "-", "D5", "E5", "F5", "-", "-", "-", "E5", "-", "D5", "-") + " " +
                    bar("B4", "-", "-", "-", "G#4", "-", "B4", "-", "E5", "-", "-", "-", "-", "-", "-", "-") + " " +
                    bar("A4", "C5", "E5", "A5", "-", "-", "-", "-", ".", ".", ".", ".", ".", ".", ".", ".") + " " +
                    bar("A5", "G5", "F5", "E5", "F5", "E5", "D5", "C5", "D5", "C5", "B4", "A4", "B4", "C5", "D5", "-") + " " +
                    bar("G5", "F5", "E5", "D5", "E5", "D5", "C5", "B4", "C5", "B4", "A4", "G4", "A4", "B4", "C5", "-") + " " +
                    bar("B4", "-", "C5", "-", "D5", "-", "E5", "-", "F5", "-", "G5", "-", "G#5", "-", "B5", "-") + " " +
                    bar("A5", "-", "-", "-", "-", "-", "-", "-", "E5", "-", "-", "-", "-", "-", "-", "-"),
                    drums=["groove", "groove", "groove", "fill", "drive", "drive", "dbl", "fill2"], crash=True),
    ),
    order=["riff", "verse", "chorus", "riff", "verse", "bridge", "chorus"],
)

# ---- «Цитадель» — босс: тяжёлый металкор, 150 BPM, до-минор (гармонический), строй C ----
_bR1 = bar("C2", ".", "C2", "C2", "C#2!", "-", "C2", ".", "C2", "C2", "G2!", "-", "F#2!", "-", "C2", ".")
_bR2 = bar("C2", ".", "C2", "C2", "C#2!", "-", "C2", ".", "C2", "C2", "D#2!", "-", "D2!", "-", "C#2!", "-")
_bCh = chords8("C2", "G#1", "A#1", "G1")
_bLd = (bar("G4", "-", "G#4", "-", "B4", "-", "C5", "-", "-", "-", "D#5", "-", "D5", "-", "C5", "-") + " " +
        bar("G#4", "-", "-", "-", "-", "-", "G4", "-", "F4", "-", "G4", "-", "G#4", "-", "-", "-") + " " +
        bar("A#4", "-", "-", "-", "C5", "-", "D5", "-", "D#5", "-", "-", "-", "F5", "-", "D#5", "-") + " " +
        bar("D5", "-", "-", "-", "-", "-", "B4", "-", "G4", "-", "-", "-", "-", "-", "-", "-"))
_bLd2 = _bLd.rsplit(" ", 16)[0] + " " + bar("D5", "-", "-", "-", "B4", "-", "D5", "-", "G5", "-", "-", "-", "-", "-",
                                             "-", "-")
_bBrk = (bar("C2", ".", ".", ".", "C2", ".", ".", ".", "C2", ".", "C2", ".", "C#2!", "-", "-", "-") + " " +
         bar("C2", ".", ".", ".", "C2", ".", ".", ".", "C2", "C2", "C2", "C2", "G1!", "-", "F#1!", "-"))
_bSolo = (bar("C5", "D#5", "G5", "C6", "B5", "G5", "D#5", "C5", "G#4", "C5", "D#5", "G#5", "G5", "D#5", "C5", "G#4") + " " +
          bar("A#4", "D5", "F5", "A#5", "G#5", "F5", "D5", "A#4", "G4", "B4", "D5", "G5", "F5", "D5", "B4", "G4") + " " +
          bar("C5", "-", "B4", "C5", "D5", "-", "D#5", "-", "F5", "-", "G5", "-", "G#5", "-", "G5", "-") + " " +
          bar("B5", "-", "-", "-", "G5", "-", "D5", "-", "B4", "-", "-", "-", ".", ".", ".", "."))
BOSS = dict(
    bpm=150, drive=11.0, tone=0.5, lead_vol=0.4, drums=DRUMS_METAL, crush_bits=8,
    sections=dict(
        intro=_sec(32, gtr=bar(hold("C2", 8), hold("C#2", 8)) + " " + bar(hold("C2", 8), hold("G1", 4), hold("F#1", 4)),
                   drums=["intro", "fill2"], crash=True),
        riff=_sec(64, gtr=rep(_bR1 + " " + _bR2, 2), drums=["follow", "follow", "follow", "fill"], crash=True),
        chorus=_sec(64, gtr=rep(_bCh, 2), lead=_bLd + " " + _bLd2,
                    drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
        brk=_sec(64, gtr=rep(_bBrk, 2), drums=["half", "half", "half2", "fill2"], crash=True),
        solo=_sec(64, gtr=rep(_bCh, 2), lead=_bSolo + " " + _bSolo,
                  drums=["dbl", "dbl", "dbl", "fill", "dbl", "dbl", "dbl", "fill2"], crash=True),
    ),
    order=["intro", "riff", "chorus", "riff", "brk", "solo", "chorus"],
)

# ---- «Позывной» — меню: мелодичный рок-гимн, 126 BPM, ми-минор ----
_mv = (bar("E2", "E2", "E2", "E2", "E2", "E2", "G2!", "-", "E2", "E2", "E2", "E2", "A2!", "-", "G2!", "-") + " " +
       bar("C2", "C2", "C2", "C2", "C2", "C2", "D2!", "-", "D2", "D2", "D2", "D2", "B1!", "-", "-", "-"))
_mch = chords8("E2", "C2", "G2", "D2")
_mld = (bar("B4", "-", "-", "-", "E5", "-", "-", "-", "D5", "-", "B4", "-", "A4", "-", "G4", "-") + " " +
        bar("E5", "-", "-", "-", "-", "-", "G5", "-", "F#5", "-", "E5", "-", "D5", "-", "-", "-") + " " +
        bar("D5", "-", "-", "-", "B4", "-", "D5", "-", "G5", "-", "-", "-", "F#5", "-", "E5", "-") + " " +
        bar("F#5", "-", "-", "-", "-", "-", "-", "-", "A5", "-", "-", "-", "F#5", "-", "-", "-"))
_mld2 = _mld.rsplit(" ", 16)[0] + " " + bar("F#5", "-", "-", "-", "G5", "-", "F#5", "-", "E5", "-", "-", "-", "-", "-",
                                             "-", "-")
_mvl = (bar(".", ".", ".", ".", "E4", "-", "G4", "-", "B4", "-", "-", "-", "A4", "-", "G4", "-") + " " +
        bar("C5", "-", "-", "-", "B4", "-", "A4", "-", "B4", "-", "-", "-", "-", "-", "-", "-") + " " +
        bar(".", ".", ".", ".", "E4", "-", "G4", "-", "B4", "-", "-", "-", "D5", "-", "E5", "-") + " " +
        bar("D5", "-", "-", "-", "B4", "-", "A4", "-", "F#4", "-", "-", "-", "-", "-", "-", "-"))
MENU = dict(
    bpm=126, drive=7.5, tone=0.56, lead_vol=0.44, drums=DRUMS_METAL,
    sections=dict(
        intro=_sec(32, gtr=chords8("E2", "C2"), lead=bar("B4", "-", "-", "-", "-", "-", "-", "-", "G4", "-", "-", "-",
                                                         "A4", "-", "-", "-") + " " +
                   bar("E4", "-", "-", "-", "-", "-", "-", "-", ".", ".", ".", ".", ".", ".", ".", "."),
                   drums=["soft", "fill"], crash=True),
        verse=_sec(64, gtr=rep(_mv, 2), lead=_mvl, drums=["beat", "beat", "beat", "fill"], crash=True),
        chorus=_sec(64, gtr=rep(_mch, 2), lead=_mld + " " + _mld2,
                    drums=["chorus", "chorus", "chorus", "fill", "chorus", "chorus", "chorus", "fill2"], crash=True),
    ),
    order=["intro", "verse", "chorus", "verse", "chorus"],
)

# ---- «Ангар» — спокойный рок-грув, 104 BPM, ля-минор (почти чистый звук) ----
_harp = lambda r: rep(r + "! - " + r + " " + r, 4)  # noqa: E731
HANGAR = dict(
    bpm=104, drive=3.2, tone=0.5, lead_vol=0.38, lead_tone="clean", drums=DRUMS_METAL, crush_bits=8,
    sections=dict(
        a=_sec(64, gtr=" ".join(_harp(r) for r in ("A2", "F2", "C3", "G2")) + " " +
               " ".join(_harp(r) for r in ("A2", "F2", "D2", "E2")),
               lead=bar("E5", "-", "-", "-", "C5", "-", "-", "-", "D5", "-", "E5", "-", "-", "-", ".", ".") + " " +
               bar("F5", "-", "-", "-", "E5", "-", "C5", "-", "A4", "-", "-", "-", ".", ".", ".", ".") + " " +
               bar("G4", "-", "-", "-", "C5", "-", "-", "-", "E5", "-", "-", "-", "D5", "-", "C5", "-") + " " +
               bar("B4", "-", "-", "-", "-", "-", "-", "-", "D5", "-", "-", "-", ".", ".", ".", ".") + " " +
               bar("E5", "-", "-", "-", "A5", "-", "-", "-", "G5", "-", "E5", "-", "-", "-", ".", ".") + " " +
               bar("F5", "-", "-", "-", "E5", "-", "D5", "-", "C5", "-", "-", "-", ".", ".", ".", ".") + " " +
               bar("D5", "-", "-", "-", "F5", "-", "-", "-", "A5", "-", "-", "-", "F5", "-", "D5", "-") + " " +
               bar("E5", "-", "-", "-", "-", "-", "-", "-", "G#4", "-", "-", "-", "B4", "-", "-", "-"),
               drums=["groove", "groove", "groove", "ride", "groove", "groove", "groove", "fill"], crash=True),
        b=_sec(64, gtr=chords8("F2", "G2", "A2", "A2") + " " + chords8("F2", "G2", "E2", "E2"),
               lead=bar("A4", "C5", "E5", "A5", "G5", "-", "E5", "-", "D5", "-", "C5", "-", "D5", "-", "E5", "-") + " " +
               bar("B4", "D5", "G5", "B5", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "D5", "-", "-", "-") + " " +
               bar("C5", "-", "-", "-", "E5", "-", "-", "-", "A5", "-", "-", "-", "-", "-", "-", "-") + " " +
               bar("G5", "-", "F5", "-", "E5", "-", "C5", "-", "A4", "-", "-", "-", "-", "-", "-", "-") + " " +
               bar("A4", "C5", "F5", "A5", "G5", "-", "F5", "-", "E5", "-", "C5", "-", "D5", "-", "E5", "-") + " " +
               bar("B4", "D5", "G5", "B5", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "D5", "-", "-", "-") + " " +
               bar("E5", "-", "-", "-", "G#5", "-", "-", "-", "B5", "-", "-", "-", "-", "-", "-", "-") + " " +
               bar("G#5", "-", "-", "-", "-", "-", "-", "-", "E5", "-", "-", "-", "-", "-", "-", "-"),
               drums=["drive", "drive", "drive", "fill", "drive", "drive", "drive", "fill2"], crash=True),
    ),
    order=["a", "b", "a"],
)

SONGS = {"battle": BATTLE, "battle_b": BATTLE_B, "boss": BOSS, "menu": MENU, "hangar": HANGAR}
TITLES = {"battle": "Стальной шторм", "battle_b": "Форсаж", "boss": "Цитадель", "menu": "Позывной",
          "hangar": "Ангар"}
