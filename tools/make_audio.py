#!/usr/bin/env python3
"""Generate the short procedural SFX used by Aube Fracturée."""

import math
import os
import random
import struct
import wave

SR = 22050
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audio")


def silence(seconds):
    return [0.0] * int(SR * seconds)


def adsr(n, attack=0.01, release=0.25, curve=1.6):
    a = max(1, int(SR * attack))
    r = max(1, int(SR * release))
    out = []
    for i in range(n):
        if i < a:
            env = i / a
        elif i > n - r:
            env = max(0.0, (n - i) / r)
        else:
            env = 1.0
        out.append(env ** curve)
    return out


def tone(freq, seconds, kind="sine", volume=0.5, glide=None, attack=0.01, release=0.2):
    n = int(SR * seconds)
    env = adsr(n, attack, release)
    out = []
    phase = 0.0
    for i in range(n):
        f = freq
        if glide is not None:
            f = freq + (glide - freq) * (i / max(1, n - 1))
        phase += 2.0 * math.pi * f / SR
        if kind == "sine":
            raw = math.sin(phase)
        elif kind == "triangle":
            raw = 2.0 / math.pi * math.asin(math.sin(phase))
        elif kind == "square":
            raw = 1.0 if math.sin(phase) >= 0 else -1.0
        else:
            raw = 0.0
        out.append(raw * env[i] * volume)
    return out


def noise(seconds, volume=0.35, attack=0.002, release=0.12, lowpass=0.25):
    n = int(SR * seconds)
    env = adsr(n, attack, release, 2.0)
    out = []
    value = 0.0
    rnd = random.Random(7)
    for i in range(n):
        value += (rnd.uniform(-1, 1) - value) * lowpass
        out.append(value * env[i] * volume)
    return out


def mix(*tracks):
    length = max(len(t) for t in tracks)
    out = [0.0] * length
    for track in tracks:
        for i, sample in enumerate(track):
            out[i] += sample
    return [max(-1.0, min(1.0, s)) for s in out]


def add_at(target, source, at):
    start = int(SR * at)
    end = start + len(source)
    if len(target) < end:
        target.extend([0.0] * (end - len(target)))
    for i, sample in enumerate(source):
        target[start + i] += sample
    return target


def save(name, samples):
    path = os.path.join(OUT, name)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        frames = bytearray()
        for sample in samples:
            frames += struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767))
        handle.writeframes(frames)
    print(f"{name}: {len(samples) / SR:.2f}s")


os.makedirs(OUT, exist_ok=True)

save("ui_move.wav", tone(880, 0.045, "sine", 0.16, release=0.03))
save(
    "ui_confirm.wav",
    mix(tone(660, 0.09, "triangle", 0.2, release=0.05), tone(990, 0.12, "sine", 0.14, release=0.08)),
)
save("hit.wav", mix(tone(110, 0.16, "sine", 0.4, glide=60, release=0.14), noise(0.14, 0.22)))
crit = mix(
    tone(110, 0.2, "sine", 0.45, glide=55, release=0.18),
    noise(0.16, 0.28),
    tone(1500, 0.1, "triangle", 0.12, glide=2200, release=0.09),
)
save("crit.wav", crit)
save(
    "magic.wav",
    mix(
        tone(320, 0.48, "sine", 0.2, glide=900, attack=0.04, release=0.3),
        tone(640, 0.42, "triangle", 0.1, glide=1800, attack=0.05, release=0.3),
        noise(0.3, 0.05, attack=0.08, release=0.2, lowpass=0.08),
    ),
)
heal_notes = silence(0.02)
add_at(heal_notes, tone(523, 0.16, "sine", 0.18, release=0.14), 0.0)
add_at(heal_notes, tone(659, 0.16, "sine", 0.16, release=0.14), 0.09)
add_at(heal_notes, tone(784, 0.24, "sine", 0.14, release=0.2), 0.18)
save("heal.wav", heal_notes)
save(
    "guard.wav",
    mix(tone(220, 0.18, "triangle", 0.25, release=0.15), tone(1320, 0.1, "sine", 0.09, release=0.08)),
)
victory = silence(0.02)
for i, freq in enumerate([523, 659, 784, 1046]):
    add_at(victory, tone(freq, 0.28 if i == 3 else 0.18, "triangle", 0.2, release=0.22), i * 0.13)
save("victory.wav", victory)
defeat = silence(0.02)
for i, freq in enumerate([392, 330, 262, 196]):
    add_at(defeat, tone(freq, 0.34 if i == 3 else 0.24, "sine", 0.2, release=0.28), i * 0.17)
save("defeat.wav", defeat)
