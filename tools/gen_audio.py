#!/usr/bin/env python3
"""Synthé chiptune déterministe (bibliothèque standard seulement).

Génère assets/audio/sfx/<id>.wav et assets/audio/music/<id>.wav (22 050 Hz, mono,
16 bits). Les musiques et les ambiances bouclent sans couture : la queue des notes
qui dépasse la fin est réinjectée au début.

    python3 tools/gen_audio.py            # tout
    python3 tools/gen_audio.py hit coin   # seulement ces ids
"""
import math
import os
import random
import struct
import sys
import wave
import zlib

SR = 22050
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "audio")


# --- Briques de synthèse ----------------------------------------------------

def wave_at(kind, phase, duty=0.5):
    p = phase % 1.0
    if kind == "sq":
        return 1.0 if p < duty else -1.0
    if kind == "tri":
        return 4.0 * abs(p - 0.5) - 1.0
    if kind == "saw":
        return 2.0 * p - 1.0
    return math.sin(2.0 * math.pi * p)


def tone(dur, f0, f1=None, kind="sq", duty=0.5, vol=0.5, attack=0.004, curve=1.5, vib=0.0, vib_rate=6.0):
    """Note avec glissando exponentiel f0 → f1, attaque linéaire et déclin en puissance."""
    n = max(1, int(dur * SR))
    out = [0.0] * n
    phase = 0.0
    a = max(1.0, attack * SR)
    ratio = (f1 / f0) if f1 else 1.0
    for i in range(n):
        t = i / n
        f = f0 * ratio ** t
        if vib:
            f *= 1.0 + vib * math.sin(2.0 * math.pi * vib_rate * i / SR)
        phase += f / SR
        env = min(1.0, i / a) * (1.0 - t) ** curve
        out[i] = wave_at(kind, phase, duty) * env * vol
    return out


def noise(dur, vol=0.5, seed=1, curve=1.5, cutoff=1.0, attack=0.002, highpass=False):
    """Bruit blanc filtré (passe-bas à un pôle ; `highpass` garde les aigus)."""
    rng = random.Random(seed)
    n = max(1, int(dur * SR))
    out = [0.0] * n
    low = 0.0
    a = max(1.0, attack * SR)
    for i in range(n):
        x = rng.uniform(-1.0, 1.0)
        low += cutoff * (x - low)
        s = x - low if highpass else low
        out[i] = s * min(1.0, i / a) * (1.0 - i / n) ** curve * vol
    return out


def mix(dst, src, at=0.0, gain=1.0):
    start = int(at * SR)
    end = start + len(src)
    if end > len(dst):
        dst.extend([0.0] * (end - len(dst)))
    for i, s in enumerate(src):
        dst[start + i] += s * gain
    return dst


def seq(notes, step, kind="sq", duty=0.5, vol=0.4, curve=1.2, gap=0.0):
    """Arpège/jingle : liste de fréquences (None = silence) jouées toutes les `step` s."""
    out = []
    for i, f in enumerate(notes):
        if f:
            mix(out, tone(step * (1.0 - gap) + 0.02, f, kind=kind, duty=duty, vol=vol, curve=curve), i * step)
    return out


def hz(name):
    """« C5 », « F#4 », « Bb3 » → fréquence."""
    m = midi(name)
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):
    pitch = NOTE[name[0]]
    rest = name[1:]
    if rest[:1] == "#":
        pitch, rest = pitch + 1, rest[1:]
    elif rest[:1] == "b":
        pitch, rest = pitch - 1, rest[1:]
    return 12 * (int(rest) + 1) + pitch


def mf(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def seed_of(name):
    return zlib.crc32(name.encode())


# --- Bruitages ----------------------------------------------------------------

def sfx_defs():
    S = {}
    S["ui_move"] = lambda: tone(0.045, 880, kind="sq", duty=0.25, vol=0.25)
    S["ui_confirm"] = lambda: seq([hz("E5"), hz("B5")], 0.06, duty=0.25, vol=0.3)
    S["ui_cancel"] = lambda: seq([hz("B4"), hz("E4")], 0.06, duty=0.25, vol=0.3)
    S["ui_open"] = lambda: tone(0.14, 380, 900, kind="tri", vol=0.45, curve=1.0)
    S["ui_close"] = lambda: tone(0.14, 900, 380, kind="tri", vol=0.45, curve=1.0)
    S["ui_error"] = lambda: tone(0.2, 150, 130, kind="sq", vol=0.3, vib=0.08, vib_rate=30, curve=0.8)
    S["text_blip"] = lambda: tone(0.035, 520, kind="sq", duty=0.5, vol=0.18, curve=1.0)
    S["step"] = lambda: noise(0.05, vol=0.35, seed=3, cutoff=0.25, curve=2.0)
    S["bump"] = lambda: tone(0.11, 130, 60, kind="tri", vol=0.6, curve=1.5)
    S["encounter"] = lambda: mix(seq([hz(n) for n in ["A4", "C#5", "E5", "A5", "C#6", "E6"]], 0.045, duty=0.25, vol=0.3, curve=1.0),
                                 tone(0.4, hz("A6"), kind="sin", vol=0.2, vib=0.01), 0.27)
    S["shatter"] = _shatter
    S["swing"] = lambda: mix(noise(0.16, vol=0.5, seed=5, cutoff=0.35, attack=0.05, curve=1.0), tone(0.12, 500, 900, kind="sin", vol=0.08))
    S["hit"] = lambda: mix(noise(0.09, vol=0.7, seed=7, cutoff=0.5, curve=2.0), tone(0.12, 160, 55, kind="sq", vol=0.45, curve=1.6))
    S["hit_crit"] = lambda: mix(mix(noise(0.14, vol=0.8, seed=8, cutoff=0.7, curve=1.8), tone(0.16, 200, 50, kind="sq", vol=0.55)),
                                tone(0.22, 1250, kind="sin", vol=0.3, curve=2.0), 0.01)
    S["perfect"] = lambda: mix(tone(0.45, hz("E6"), kind="sin", vol=0.4, curve=2.0), tone(0.45, hz("B6"), kind="sin", vol=0.25, curve=2.2), 0.04)
    S["parry"] = lambda: mix(mix(tone(0.25, 1480, kind="sq", duty=0.3, vol=0.25, curve=2.5), tone(0.3, 2220, kind="sin", vol=0.25, curve=2.0)),
                             noise(0.05, vol=0.5, seed=9, highpass=True, cutoff=0.4))
    S["guard"] = lambda: mix(tone(0.16, 240, 180, kind="tri", vol=0.6), noise(0.06, vol=0.3, seed=10, cutoff=0.3))
    S["miss"] = lambda: mix(noise(0.12, vol=0.3, seed=11, cutoff=0.25, attack=0.03, curve=1.0), tone(0.18, 620, 300, kind="tri", vol=0.3))
    S["heal"] = lambda: mix(seq([hz(n) for n in ["C6", "E6", "G6", "C7"]], 0.07, kind="tri", vol=0.35, curve=1.0),
                            tone(0.5, hz("C7"), kind="sin", vol=0.15, vib=0.01, curve=1.5), 0.2)
    S["buff"] = lambda: tone(0.32, 300, 950, kind="sq", duty=0.25, vol=0.28, curve=0.7)
    S["poison"] = lambda: mix(tone(0.36, 420, 190, kind="sq", duty=0.5, vol=0.25, vib=0.15, vib_rate=18), tone(0.1, 300, 600, kind="sin", vol=0.2), 0.2)
    S["stun"] = lambda: seq([1200, 900, 1200, 900, 1200], 0.06, kind="sq", duty=0.25, vol=0.22)
    S["charge"] = lambda: mix(tone(0.75, 80, 320, kind="saw", vol=0.35, vib=0.12, vib_rate=14, curve=0.4, attack=0.2),
                              noise(0.75, vol=0.15, seed=12, cutoff=0.1, attack=0.4, curve=0.5))
    S["skill"] = lambda: mix(tone(0.3, 500, 1600, kind="tri", vol=0.35, curve=0.8),
                             seq([hz(n) for n in ["G5", "D6", "G6"]], 0.06, kind="sq", duty=0.125, vol=0.2), 0.12)
    S["enemy_die"] = lambda: mix(tone(0.65, 640, 55, kind="sq", duty=0.5, vol=0.3, curve=1.0), noise(0.6, vol=0.35, seed=13, cutoff=0.3, curve=1.2))
    S["flee"] = lambda: mix(mix(mix(noise(0.05, vol=0.3, seed=14, cutoff=0.3), noise(0.05, vol=0.3, seed=15, cutoff=0.3), 0.09),
                                noise(0.05, vol=0.3, seed=16, cutoff=0.3), 0.18), tone(0.3, 500, 1400, kind="sin", vol=0.2), 0.1)
    S["coin"] = lambda: mix(tone(0.06, hz("B5"), kind="sq", duty=0.5, vol=0.3, curve=0.3), tone(0.28, hz("E6"), kind="sq", duty=0.5, vol=0.3, curve=1.4), 0.06)
    S["item_get"] = lambda: _jingle(["G5", "C6", "E6", "G6"], 0.08, ["C6", "E6", "G6", "C7"], 0.6)
    S["chest_open"] = lambda: mix(tone(0.22, 95, 150, kind="saw", vol=0.25, vib=0.06, vib_rate=25, curve=0.8),
                                  seq([hz("C6"), hz("G6"), hz("C7")], 0.06, kind="sin", vol=0.3), 0.2)
    S["save"] = lambda: mix(mix(tone(0.9, hz("C6"), kind="sin", vol=0.3, curve=1.6), tone(0.8, hz("G6"), kind="sin", vol=0.22, curve=1.6), 0.12),
                            tone(0.7, hz("C7"), kind="sin", vol=0.18, curve=1.6), 0.24)
    S["shard"] = lambda: mix(seq([hz(n) for n in ["G6", "C7", "E7", "G7"]], 0.09, kind="sin", vol=0.3, curve=1.4),
                             tone(1.2, hz("C7"), kind="tri", vol=0.12, vib=0.008, curve=1.2), 0.3)
    S["door_open"] = lambda: mix(noise(1.0, vol=0.4, seed=17, cutoff=0.06, attack=0.1, curve=1.0), tone(1.0, 60, 95, kind="saw", vol=0.2, curve=1.0))
    S["lighthouse_ignite"] = _ignite
    S["thunder"] = lambda: mix(noise(1.8, vol=0.9, seed=18, cutoff=0.05, attack=0.01, curve=1.2), noise(0.25, vol=0.5, seed=19, cutoff=0.6, curve=2.5))
    S["boss_roar"] = lambda: mix(tone(1.1, 115, 65, kind="saw", vol=0.45, vib=0.08, vib_rate=11, attack=0.08, curve=1.0),
                                 noise(1.1, vol=0.35, seed=20, cutoff=0.12, attack=0.08, curve=1.0))
    S["emote"] = lambda: tone(0.07, 700, 1050, kind="sq", duty=0.25, vol=0.25, curve=1.0)
    S["level_up"] = lambda: _jingle(["C5", "E5", "G5", "C6", "E6", "G6"], 0.065, ["C6", "E6", "G6"], 0.8)
    S["victory"] = lambda: _jingle(["G4", "C5", "E5", "G5", None, "E5", "G5"], 0.11, ["C5", "E5", "G5", "C6"], 1.0)
    S["defeat"] = lambda: mix(seq([hz(n) for n in ["E5", "D5", "C5", "B4"]], 0.22, kind="tri", vol=0.4, curve=0.8),
                              tone(1.0, hz("A4"), kind="tri", vol=0.4, vib=0.01, curve=1.2), 0.88)
    S["rain_loop"] = lambda: _loop_noise(4.0, "rain")
    S["waves_loop"] = lambda: _loop_noise(6.0, "waves")
    return S


def _shatter():
    out = noise(0.55, vol=0.55, seed=21, cutoff=0.8, curve=1.6)
    rng = random.Random(22)
    for i in range(14):
        mix(out, tone(0.2, rng.uniform(1800, 4200), kind="sin", vol=0.12, curve=2.5), rng.uniform(0.0, 0.35))
    return out


def _ignite():
    out = noise(2.0, vol=0.35, seed=23, cutoff=0.08, attack=0.8, curve=1.0)
    for name in ["C4", "G4", "C5", "E5"]:
        mix(out, tone(2.0, hz(name) / 2, hz(name), kind="saw", vol=0.08, attack=0.9, curve=1.0))
    mix(out, tone(1.2, hz("C7"), kind="sin", vol=0.3, curve=1.8), 0.9)
    mix(out, tone(1.0, hz("G7"), kind="sin", vol=0.15, curve=1.8), 1.0)
    return out


def _jingle(lead, step, chord, hold):
    out = seq([hz(n) if n else None for n in lead], step, kind="sq", duty=0.25, vol=0.3, curve=0.8)
    at = len(lead) * step
    for name in chord:
        mix(out, tone(hold, hz(name), kind="sq", duty=0.125, vol=0.12, curve=1.3), at)
    mix(out, tone(hold, hz(chord[0]) / 2, kind="tri", vol=0.3, curve=1.3), at)
    return out


def _loop_noise(dur, style):
    n = int(dur * SR)
    rng = random.Random(seed_of(style))
    out = [0.0] * n
    low = 0.0
    low2 = 0.0
    for i in range(n):
        x = rng.uniform(-1.0, 1.0)
        if style == "rain":
            low += 0.45 * (x - low)
            out[i] = (x - low) * 0.22
        else:
            low += 0.02 * (x - low)
            low2 += 0.2 * (x - low2)
            swell = 0.5 - 0.5 * math.cos(2.0 * math.pi * 2.0 * i / n)  # deux vagues par boucle
            out[i] = low * 1.6 * (0.25 + swell) + low2 * 0.05 * swell
    if style == "rain":
        for _ in range(int(dur * 9)):
            mix(out, tone(0.03, rng.uniform(2500, 4500), kind="sin", vol=0.05, curve=2.0), rng.uniform(0.0, dur - 0.05))
    # Fondu enchaîné fin → début pour une boucle sans clic.
    fade = int(0.25 * SR)
    for i in range(fade):
        w = i / fade
        out[i] = out[i] * w + out[n - fade + i] * (1.0 - w)
    return out[: n - fade]


# --- Musiques -----------------------------------------------------------------

CHORDS = {"": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "sus": [0, 5, 7]}
HOLD, REST = -2, -1

# Motifs : 8 croches par mesure ; un entier = n-ième note de l'accord (au-delà, octave
# supérieure), HOLD = prolonge, REST = silence.
TRACKS = {
    "title": {"bpm": 84, "chords": "Am F C G Am F Dm E", "lead": ("tri", 5, 0.32),
              "motifs": [[4, HOLD, 3, 2, 3, HOLD, HOLD, REST], [2, HOLD, 1, 0, 1, HOLD, HOLD, REST]],
              "order": [0, 1, 0, 1, 0, 1, 1, 0], "arp": 0.07, "bass": "whole", "drums": None},
    "island": {"bpm": 112, "chords": "C Am F G C Am Dm G F G Em Am F G C C", "lead": ("sq", 5, 0.2),
               "motifs": [[0, 2, 4, 2, 5, 4, 2, HOLD], [4, HOLD, 5, 4, 2, HOLD, 0, REST],
                          [5, 4, 5, 6, 4, HOLD, 2, REST], [4, 2, 0, 2, 1, HOLD, 0, REST]],
               "order": [0, 1, 0, 1, 0, 1, 0, 3, 2, 2, 2, 3, 2, 2, 3, 3], "arp": 0.05, "bass": "boom",
               "drums": "k...h...s...h..."},
    "battle": {"bpm": 148, "chords": "Em C D B7 Em C Am B7 C D Em Em C D B7 B7", "lead": ("sq", 5, 0.2),
               "motifs": [[0, 1, 2, 4, 3, 2, 1, HOLD], [4, HOLD, 3, 2, 1, 2, 0, REST], [2, 2, 4, 2, 5, 4, 2, 1]],
               "order": [0, 1, 0, 1, 0, 1, 0, 2, 2, 2, 0, 1, 2, 2, 2, 1], "arp": 0.0, "bass": "drive",
               "drums": "k.h.s.h.k.k.s.hh"},
    "boss": {"bpm": 160, "chords": "Dm Bb Gm A7 Dm Bb Gm A7 Bb C Dm Dm Gm A7 Dm A7", "lead": ("saw", 5, 0.16),
             "motifs": [[0, HOLD, 2, 1, 0, HOLD, 4, 3], [5, 4, 3, 2, 1, 2, 3, HOLD], [4, 4, 5, 4, 2, HOLD, 1, REST]],
             "order": [0, 1, 0, 1, 0, 1, 0, 1, 2, 2, 0, 1, 2, 2, 0, 1], "arp": 0.0, "bass": "pulse",
             "drums": "k.hsk.hsk.hsk.ss"},
    "finale": {"bpm": 96, "chords": "F C Dm Bb F C Bb C Dm Bb F F", "lead": ("sq", 5, 0.2),
               "motifs": [[4, HOLD, HOLD, 5, 4, 2, HOLD, REST], [2, HOLD, 4, HOLD, 5, HOLD, HOLD, REST],
                          [6, HOLD, 5, 4, 2, HOLD, HOLD, REST], [4, HOLD, HOLD, HOLD, HOLD, HOLD, HOLD, REST]],
               "order": [0, 1, 0, 2, 0, 1, 2, 1, 2, 2, 0, 3], "arp": 0.06, "bass": "half",
               "drums": "k.......s...h.h."},
}


def parse_chord(name):
    root = name[:2] if len(name) > 1 and name[1] in "#b" else name[:1]
    return midi(root + "3") % 12, CHORDS[name[len(root):]]


def chord_note(root, tones, degree, octave):
    base = 12 * (octave + 1) + root
    return base + tones[degree % len(tones)] + 12 * (degree // len(tones))


def drum(kind, seed):
    if kind == "k":
        return mix(tone(0.14, 150, 42, kind="sin", vol=0.8, curve=1.2), noise(0.01, vol=0.3, seed=seed, cutoff=0.9))
    if kind == "s":
        return mix(noise(0.13, vol=0.45, seed=seed, cutoff=0.6, curve=1.8), tone(0.06, 210, 160, kind="tri", vol=0.3))
    return noise(0.035, vol=0.22, seed=seed, cutoff=0.5, highpass=True, curve=2.0)


def render_track(spec):
    beat = 60.0 / spec["bpm"]
    eighth = beat / 2.0
    bars = spec["chords"].split()
    total = int(len(bars) * 4 * beat * SR)
    out = [0.0] * total
    kind, octave, vol = spec["lead"]
    duty = 0.25 if kind == "sq" else 0.5
    hits = 0
    for b, name in enumerate(bars):
        root, tones = parse_chord(name)
        start = b * 4 * beat
        motif = spec["motifs"][spec["order"][b]]
        # Mélodie : chaque note dure jusqu'au prochain événement.
        i = 0
        while i < 8:
            degree = motif[i]
            length = 1
            while i + length < 8 and motif[i + length] == HOLD:
                length += 1
            if degree >= 0:
                f = mf(chord_note(root, tones, degree, octave))
                mix(out, tone(length * eighth * 0.95, f, kind=kind, duty=duty, vol=vol, curve=0.6, vib=0.006, attack=0.01), start + i * eighth)
            i += length
        # Arpège en doubles croches.
        if spec["arp"]:
            for s in range(16):
                f = mf(chord_note(root, tones, s % 4 if s % 8 < 4 else 3 - s % 4, 4))
                mix(out, tone(eighth / 2 * 0.9, f, kind="sq", duty=0.125, vol=spec["arp"], curve=1.5), start + s * eighth / 2)
        # Basse.
        low = 12 * 3 + root - (12 if root > 4 else 0)
        style = spec["bass"]
        if style == "whole":
            mix(out, tone(4 * beat, mf(low), kind="tri", vol=0.4, curve=0.8, attack=0.05), start)
        elif style == "half":
            for h in range(2):
                mix(out, tone(2 * beat * 0.95, mf(low + (7 if h else 0)), kind="tri", vol=0.42, curve=0.7), start + h * 2 * beat)
        elif style == "boom":
            for q in range(4):
                mix(out, tone(beat * 0.8, mf(low + (0 if q % 2 == 0 else 7)), kind="tri", vol=0.45, curve=1.0), start + q * beat)
        elif style == "drive":
            for e in range(8):
                mix(out, tone(eighth * 0.85, mf(low + (12 if e % 2 else 0)), kind="tri", vol=0.45, curve=0.8), start + e * eighth)
        else:  # pulse
            for s in range(16):
                mix(out, tone(eighth / 2 * 0.8, mf(low), kind="saw", vol=0.16, curve=1.2), start + s * eighth / 2)
            mix(out, tone(4 * beat, mf(low - 12), kind="tri", vol=0.3, curve=0.5), start)
        # Batterie.
        if spec["drums"]:
            for s, ch in enumerate(spec["drums"]):
                if ch != ".":
                    hits += 1
                    mix(out, drum(ch, hits), start + s * eighth / 2)
    # Boucle : la queue revient au début.
    for i in range(total, len(out)):
        out[i - total] += out[i]
    return out[:total]


# --- Sortie ---------------------------------------------------------------------

def write_wav(path, samples, peak=0.85):
    top = max(1e-9, max(abs(s) for s in samples))
    gain = peak / top
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frames = bytearray()
    for s in samples:
        v = s * gain
        v = v / (1.0 + abs(v) * 0.15)  # légère saturation douce
        frames += struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767))
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(bytes(frames))


def main(only):
    sfx = sfx_defs()
    for name, build in sfx.items():
        if not only or name in only:
            write_wav(os.path.join(ROOT, "sfx", name + ".wav"), build(), 0.8 if name.endswith("_loop") else 0.85)
            print("sfx", name)
    for name, spec in TRACKS.items():
        if not only or name in only:
            write_wav(os.path.join(ROOT, "music", name + ".wav"), render_track(spec), 0.8)
            print("music", name)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
