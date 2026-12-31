#!/usr/bin/env python3
"""Bande-son de Port-Brumaire : synthétiseur hors ligne déterministe (numpy + soundfile).

Écrit assets/audio/music/<id>.ogg (stéréo 44 100 Hz, Vorbis) et assets/audio/sfx/<id>.wav (mono 16 bits).
Tout se calcule sur un tampon circulaire : une queue de note, d'écho ou de réverbération qui dépasse
la fin revient au début, donc les boucles n'ont pas de couture.

    .ci/venv/bin/python tools/gen_audio.py              # tout
    .ci/venv/bin/python tools/gen_audio.py title laser  # seulement ces ids
"""
import math
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product

import numpy as np
import soundfile as sf

SR = 44100
TABLE = 2048
TAU = 2 * np.pi
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "audio")


# --- Outils -------------------------------------------------------------------

def rng(*key):
    """Hasard reproductible, propre à chaque usage."""
    return np.random.default_rng(zlib.crc32(repr(key).encode()))


def times(seconds):
    """Axe du temps, en secondes."""
    return np.arange(int(seconds * SR)) / SR


def fall(t, ring):
    """Déclin exponentiel qui atteint exactement zéro à la fin du son."""
    return np.exp(-t / ring) * (1 - t / t[-1])


def db(gain):
    """Décibels → facteur."""
    return 10 ** (gain / 20)


def hz(note):
    """Numéro MIDI → fréquence."""
    return 440 * 2 ** ((note - 69) / 12)


def midi(name):
    """« C5 », « F#4 », « Bb3 » → numéro MIDI."""
    return 12 * (int(name[-1]) + 1) + pitch_class(name[:-1])


def pitch_class(name):
    """« C# » → 1 : demi-tons au-dessus de do."""
    return "C D EF G A B".index(name[0]) + name.count("#") - name.count("b")


def pan(x, side=0.0):
    """Place un son mono dans l'image stéréo (-1 gauche, 1 droite) à puissance constante."""
    angle = (side + 1) * np.pi / 4
    return np.stack([x * np.cos(angle), x * np.sin(angle)]) * math.sqrt(2)


def add(buffer, sound, at, gain=1.0):
    """Ajoute un son au tampon circulaire : ce qui dépasse la fin revient au début."""
    n = buffer.shape[-1]
    at %= n
    while sound.shape[-1]:
        part = sound[..., : n - at]
        buffer[..., at : at + part.shape[-1]] += part * gain
        sound, at = sound[..., n - at :], 0


# --- Filtres et effets ----------------------------------------------------------

def lp(cut, order=2):
    """Courbe passe-bas (Butterworth)."""
    return lambda f: (1 + (f / cut) ** (2 * order)) ** -0.5


def hp(cut, order=2):
    """Courbe passe-haut (Butterworth)."""
    return lambda f: (1 + (cut / np.maximum(f, 0.01)) ** (2 * order)) ** -0.5


def band(centre, octaves=1.0):
    """Courbe passe-bande en cloche, large de `octaves`."""
    return lambda f: np.exp(-((np.log2(np.maximum(f, 1) / centre) / octaves) ** 2))


def shape(x, *curves):
    """Égalise x par son spectre entier : filtrage circulaire, sans couture."""
    n = x.shape[-1]
    f = np.fft.rfftfreq(n, 1 / SR)
    gain = math.prod(curve(f) for curve in curves).astype(np.float32)
    return np.fft.irfft(np.fft.rfft(x) * gain, n)


def sweep(x, gain, size=1024):
    """Filtre variable (mono) : gain(fréquences, temps) appliqué par blocs recouvrants."""
    n, hop = len(x), size // 4
    starts = np.arange(math.ceil(n / hop))[:, None] * hop
    index = (starts + np.arange(size)) % n
    window = np.hanning(size + 1)[:-1] ** 0.5
    blocks = np.fft.rfft(x[index] * window) * gain(np.fft.rfftfreq(size, 1 / SR), (starts + size / 2) / SR)
    total = np.bincount(index.ravel(), (np.fft.irfft(blocks, size) * window).ravel(), n)
    return total / np.bincount(index.ravel(), np.broadcast_to(window**2, index.shape).ravel(), n)


def hiss(n, *curves, seed=0, channels=1):
    """Bruit coloré périodique sur n échantillons (phases tirées au sort), ramené à RMS = 1."""
    f = np.fft.rfftfreq(n, 1 / SR)
    phases = np.exp(1j * rng("hiss", seed).uniform(0, TAU, (channels, len(f))))
    x = np.fft.irfft(phases * math.prod(curve(f) for curve in curves) * (f > 15), n)
    x /= np.sqrt((x**2).mean(-1, keepdims=True))
    return x if channels > 1 else x[0]


@lru_cache(8)
def room(rt, bright):
    """Réponse impulsionnelle stéréo : un bruit dont chaque bande s'éteint à son rythme, les aigus d'abord."""
    t = times(rt * 1.1)
    noise = rng("room").standard_normal((2, len(t)))
    ir = np.zeros_like(noise)
    for low, high, life in ((0, 250, 1.0), (250, 1200, 1.0), (1200, 4000, 0.7 * bright), (4000, SR, 0.35 * bright)):
        ir += shape(noise, lambda f: ((f >= low) & (f < high)) * 1.0) * np.exp(-6.9 * t / (rt * life))
    ir *= 1 - np.exp(-t / 0.012)
    return np.pad(ir / math.sqrt((ir**2).sum() / 2), ((0, 0), (int(0.018 * SR), 0))).astype(np.float32)


def reverb(x, rt=2.5, bright=1.0):
    """Son mouillé seul, par convolution circulaire."""
    n = x.shape[-1]
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(room(rt, bright), n), n)


def echo(x, delay, feedback=0.5, tone=2600):
    """Écho ping-pong seul : la somme infinie des répétitions s'écrit d'un coup en fréquence."""
    n = x.shape[-1]
    f = np.fft.rfftfreq(n, 1 / SR)
    tap = feedback * lp(tone, 1)(f) * hp(160, 1)(f) * np.exp(-1j * TAU * f * delay)
    wet = np.fft.rfft(x.mean(0)) / (1 - tap * tap)
    return np.fft.irfft(np.stack([wet * tap, wet * tap * tap]), n)


def warp(x, depth, cycles):
    """Lecture à vitesse ondulante (pleurage de bande, chorus) ; `cycles` entier préserve la boucle."""
    n = x.shape[-1]
    i = np.arange(n)
    out = np.empty_like(x)
    for side, offset in ((0, 0.0), (1, 0.25)):
        where = (i + depth * SR * (1 + np.sin(TAU * (cycles * i / n + offset)))) % n
        k = where.astype(int)
        out[side] = x[side][k] + (where - k) * (x[side][(k + 1) % n] - x[side][k])
    return out


def level(x):
    """Niveau RMS (dB) des seuls passages joués, mesuré par tranches de 0,4 s."""
    block = int(0.4 * SR)
    power = (x[:, : x.shape[1] // block * block].reshape(2, -1, block) ** 2).mean((0, 2))
    return 10 * math.log10(power[power > power.max() * 0.03].mean() + 1e-12)


# --- Oscillateurs et instruments ------------------------------------------------

def formants(*peaks):
    """Timbre vocal : dents de scie sculptées par des formants (fréquence, gain, largeur en Hz)."""
    return lambda h, f: sum(g * np.exp(-(((f - c) / w) ** 2)) for c, g, w in peaks) / h**0.7 + 0.02 / h


# Amplitude de chaque harmonique h (de fréquence f).
WAVES = {
    "saw": lambda h, f: 1 / h,
    "square": lambda h, f: (h % 2) / h,
    "pulse": lambda h, f: np.sin(np.pi * h * 0.22) / h,
    "tri": lambda h, f: (h % 2) / h**2,
    "soft": lambda h, f: 1 / h**1.7,
    "glass": lambda h, f: np.isin(h, (1, 2, 5, 8)) / h**0.9,
    "organ": lambda h, f: np.select([h == k for k in (1, 2, 3, 4, 6, 8, 12, 16)], (1, 0.8, 0.3, 0.55, 0.25, 0.3, 0.1, 0.08), 0.0),
    "ah": formants((760, 1.0, 190), (1180, 0.6, 210), (2750, 0.28, 420), (3500, 0.12, 500)),
    "oo": formants((340, 1.0, 130), (820, 0.22, 170), (2500, 0.06, 400)),
}


@lru_cache(256)
def periods(wave, f0, cuts, q):
    """Une période par coupure : le filtre s'applique harmonique par harmonique, donc sans repliement."""
    h = np.arange(1, min(int(17000 / f0), TABLE // 4) + 1)
    r = h * f0 / np.array(cuts)[:, None]
    gain = WAVES[wave](h, h * f0) / np.sqrt(((1 - r * r) ** 2 + (r / q) ** 2) * (1 + r**4))
    spectrum = np.zeros((len(cuts), TABLE // 2 + 1), complex)
    spectrum[:, 1 : len(h) + 1] = -0.5j * TABLE * gain
    wave = np.fft.irfft(spectrum, TABLE)
    return np.concatenate([wave, wave[:, :1]], 1).astype(np.float32)


def read(table, phase, row):
    """Lit la table d'ondes par interpolation bilinéaire (phase, coupure)."""
    x = (phase - np.floor(phase)) * TABLE
    i = x.astype(np.int32)
    f = (x - i).astype(np.float32)
    flat, width = table.ravel(), TABLE + 1

    def line(k):
        a = flat[k * width + i]
        return a + f * (flat[k * width + i + 1] - a)

    if len(table) == 1:
        return line(0)
    k = row.astype(np.int32)
    low = line(k)
    return low + (row - k).astype(np.float32) * (line(k + 1) - low)


def synth(wave="saw", voices=1, detune=0.0, width=0.0, sub=0.0, a=0.005, d=0.3, s=0.7, r=0.1,
          cut=16000, env=0.0, decay=0.2, q=0.7, vib=0.0, rate=5.2, glide=0.0, drive=0.0):
    """Synthé soustractif : voix désaccordées, filtre à enveloppe (`decay` < 0 : il s'ouvre), vibrato, portamento."""

    def play(note, seconds, vel, before, light):
        t = times(seconds + r)
        f0 = hz(note)
        dice = rng(wave, voices, detune, note)
        opening = env * (np.exp(-t / decay) if decay > 0 else 1 - np.exp(t / decay))
        opening += light + math.log2(cut * (0.45 + 0.55 * vel) * (f0 / 220) ** 0.35)
        low, high = opening.min(), opening.max()
        rows = 1 + math.ceil((high - low) * 5)
        table = periods(wave, round(f0, 3), tuple(2 ** np.linspace(low, high, rows)), q)
        row = np.minimum((opening - low) / max(high - low, 1e-9) * (rows - 1), rows - 1.001)
        phase = f0 * t
        if glide and before:
            phase = np.cumsum(f0 * 2 ** ((before - note) / 12 * np.exp(-t / glide))) / SR
        swing = f0 * (2 ** (vib / 1200) - 1) / rate * np.clip(t / 0.5 - 0.3, 0, 1)
        out = np.zeros((2, len(t)))
        for i in range(voices):
            place = 2 * i / (voices - 1) - 1 if voices > 1 else 0.0
            speed = 2 ** (detune * place / 1200)
            drift = swing * np.sin(TAU * (rate * dice.uniform(0.9, 1.1) * t + dice.random())) if vib else 0
            out += pan(read(table, phase * speed + drift + dice.random(), row), width * place * (-1) ** i)
        out = out / math.sqrt(voices) + sub * np.sin(TAU * phase)
        body = np.minimum(t / a, 1) * (s + (1 - s) * np.exp(-np.maximum(t - a, 0) / d))
        out *= body * np.clip(1 - (t - seconds) / r, 0, 1) ** 2
        return np.tanh(out * drive) / math.tanh(drive) if drive else out

    return play


def modal(f0, partials, seed=0, attack=0.0015):
    """Banque de résonateurs (rapport, amplitude, déclin en s) : cordes, lames, verre, métal."""
    dice = rng("modal", seed)
    out = np.zeros(int(7 * max(p[2] for p in partials) * SR))
    for ratio, gain, ring in partials:
        t = times(7 * ring)
        if f0 * ratio < 17000:
            out[: len(t)] += gain * fall(t, ring) * np.sin(TAU * f0 * ratio * t + dice.uniform(0, 0.6))
    return out * np.minimum(np.arange(len(out)) / (attack * SR), 1)


def struck(partials, spread=0.6, attack=0.0015, cents=lambda note: 0.0):
    """Instrument frappé ou pincé qui résonne librement ; `partials(f0, vel)` décrit le timbre."""

    def play(note, seconds, vel, before, light):
        f0 = hz(note + cents(note) / 100)
        return np.stack([modal(f0 * 2 ** (side * spread / 1200), partials(f0, vel), (note, side), attack) for side in (-1, 1)])

    return play


def fm(ratio, index, bite, ring, shimmer=0.0, spread=2.0):
    """Percussion FM à deux opérateurs : cloche, piano électrique, pincement doré."""

    def play(note, seconds, vel, before, light):
        t = times(6 * ring)
        out = []
        for side in (-1, 1):
            f0 = hz(note + side * spread / 100)
            bend = index * vel * np.exp(-t / bite) * np.sin(TAU * f0 * ratio * t)
            tine = shimmer * vel * np.exp(-t / 0.06) * np.sin(TAU * min(f0 * 14, 9000) * t)
            out.append((np.sin(TAU * f0 * t + bend) + tine) * fall(t, ring))
        return np.stack(out) * np.minimum(t / 0.002, 1)

    return play


def piano(f0, vel):
    """Piano feutré : marteau mou (peu d'aigus), cordes légèrement inharmoniques."""
    h = np.arange(1, 15)
    ratio = h * np.sqrt((1 + 4e-4 * h * h) / (1 + 4e-4))
    gain = lp(1000 * (0.5 + vel))(ratio * f0) / h**1.15
    ring = 1.5 * (220 / f0) ** 0.45 / (1 + 0.3 * h)
    return list(zip(ratio, gain, ring)) + [(110 / f0, 0.05, 0.02), (187 / f0, 0.04, 0.012)]


def string(bright, ring):
    """Corde pincée : le point d'attaque creuse le spectre, les harmoniques hautes s'éteignent d'abord."""
    h = np.arange(1, 26)
    return lambda f0, vel: list(zip(h, np.abs(np.sin(np.pi * h * 0.17)) / h * lp(bright * (0.5 + vel))(h * f0), ring / (1 + 0.16 * h)))


def out_of_tune(note):
    """Piano de l'hôpital : chaque touche garde toujours le même défaut, le ré est franchement bas."""
    return {2: -34, 7: 13, 9: -11, 11: 0, 6: 22, 0: -15}.get(note % 12, 6)


# --- Batterie et textures -------------------------------------------------------

def thump(f0, jump, drop, ring, drive=1.5):
    """Sinus dont la hauteur chute d'un coup : grosse caisse, tom, impact."""
    t = times(6 * ring)
    x = np.sin(TAU * np.cumsum(f0 * (1 + jump * np.exp(-t / drop))) / SR) * fall(t, ring)
    return np.tanh(x * drive) / math.tanh(drive)


def burst(seconds, ring, *curves, seed=0, attack=0.001):
    """Bouffée de bruit stéréo filtré."""
    t = times(seconds)
    edges = np.minimum(t / attack, 1) * np.minimum((seconds - t) / 0.004, 1)
    return hiss(len(t), *curves, seed=seed, channels=2) * np.exp(-t / ring) * edges


def layers(*sounds):
    """Superpose des sons (mono ou stéréo) de durées différentes."""
    out = np.zeros((2, max(s.shape[-1] for s in sounds)))
    for sound in sounds:
        out[:, : sound.shape[-1]] += sound
    return out


def drum(build):
    """Percussion : ignore hauteur et durée, ne dépend que de la frappe."""
    return lambda note, seconds, vel, before, light: layers(build())


def gated_snare(body, gate, bright):
    """Caisse claire des années 80 : une réverbération pleine, coupée net."""
    tail = burst(gate, 0.3, hp(500), lp(bright), seed="gate") * 0.16
    return layers(thump(body, 0.7, 0.012, 0.055), burst(0.16, 0.045, hp(1100), lp(bright), seed="snap") * 0.3, tail)


def clap():
    """Claquement de mains : trois bouffées brèves, puis une plus longue."""
    hands = [burst(0.2, ring, hp(900), lp(6500), seed=i) * 0.4 for i, ring in enumerate((0.012, 0.012, 0.012, 0.09))]
    return layers(*[np.pad(hand, ((0, 0), (int(i * 0.011 * SR), 0))) for i, hand in enumerate(hands)])


def plate(f0, ring, seed):
    """Tôle frappée : modes inharmoniques."""
    dice = rng("plate", seed)
    ratios = np.array([1, 1.47, 1.98, 2.56, 3.39, 4.13, 5.43, 6.8]) * dice.uniform(0.98, 1.02, 8)
    side = [modal(f0 * k, [(r, 1 / (1 + i * 0.45), ring / (1 + i * 0.4)) for i, r in enumerate(ratios)], seed) for k in (0.998, 1.002)]
    return np.stack(side) * 0.3


def drip(f0):
    """Goutte d'eau : un sinus bref dont la hauteur remonte."""
    t = times(0.12)
    return pan(np.sin(TAU * f0 * (t + 4 * t * t)) * fall(t, 0.02) * np.minimum(t / 0.001, 1))


def train(note, seconds, vel, before, light):
    """Rame fantôme : un grondement passe de gauche à droite, avec les joints des rails et une plainte de frein."""
    n = int(seconds * SR)
    x = np.linspace(-1, 1, n)
    near = np.exp(-((x / 0.42) ** 2))
    rumble = hiss(n, hp(45), lp(260), seed="train") * 0.5
    for at in np.arange(0, seconds, 0.62):
        for gap in (0, 0.13):
            add(rumble, thump(95, 0.8, 0.01, 0.03) * 0.5, int((at + gap) * SR))
    t = times(seconds)[:n]
    squeal = sum(np.sin(TAU * f * (t + 0.004 * np.sin(TAU * 0.3 * t))) for f in (1870, 2110, 2795))
    moving = (rumble + 0.03 * squeal * np.exp(-(((x - 0.25) / 0.2) ** 2))) * near
    return np.stack([moving * np.cos((x + 1) * np.pi / 4), moving * np.sin((x + 1) * np.pi / 4)])


def riser(note, seconds, vel, before, light):
    """Souffle qui monte jusqu'au temps suivant."""
    x = hiss(int(seconds * SR), hp(200), seed="riser", channels=2)
    t = times(seconds)
    centre = 500 * 2 ** (4 * t / seconds)
    out = np.stack([sweep(side, lambda f, at: band(np.interp(at, t, centre), 0.8)(f)) for side in x])
    return out * (t / seconds) ** 2.2 * np.minimum((seconds - t) / 0.01, 1)


def drops(n, rate, low, high, seed):
    """Gouttes : petits sinus qui montent, tirés au sort sur la boucle."""
    dice, out = rng("drops", seed), np.zeros((2, n))
    for _ in range(int(rate * n / SR)):
        t = times(0.03)
        x = np.sin(TAU * dice.uniform(low, high) * (t + 5 * t * t)) * np.exp(-t / dice.uniform(0.003, 0.008))
        add(out, pan(x, dice.uniform(-0.9, 0.9)), int(dice.integers(n)), dice.uniform(0.1, 1) ** 2)
    return out


def slow(n, cycles, depth=0.5, seed=0):
    """Ondulation lente et irrégulière entre 1 - depth et 1, périodique sur n échantillons."""
    dice = rng("slow", seed)
    x = sum(np.sin(TAU * (k * np.arange(n) / n + dice.random())) for k in cycles) / len(cycles)
    return 1 - depth * (0.5 + 0.5 * x)


def crackle(n, seed):
    """Craquements de vinyle : impulsions rares, d'intensité très inégale."""
    dice, clicks = rng("crackle", seed), np.zeros((2, n))
    count = int(9 * n / SR)
    clicks[dice.integers(0, 2, count), dice.integers(0, n, count)] = dice.exponential(1, count) ** 2 * dice.choice((-1, 1), count)
    return shape(clicks, hp(900), lp(5500)) * 6 + hiss(n, hp(400), lp(4000, 1), seed=seed, channels=2) * 0.05


# Textures qui couvrent toute la boucle : longueur en échantillons → stéréo.
BEDS = {
    "rain": lambda n: (hiss(n, hp(700), lp(7000, 1), seed="rain", channels=2) * slow(n, (3, 5, 8), 0.4)
                       + drops(n, 14, 1800, 4200, "rain") * 1.6),
    "vinyl": lambda n: crackle(n, "vinyl"),
    "breeze": lambda n: np.stack([hiss(n, band(420, 1.6), lp(1800), seed=side) * slow(n, (2, 5, 9), 0.85, side) for side in (0, 1)]),
    "hum": lambda n: hiss(n, band(100, 0.5), lp(400), seed="hum", channels=2) * slow(n, (2, 3), 0.4),
}


INSTRUMENTS = {
    # Basses : la saturation garde la ligne audible sur un haut-parleur de téléphone.
    "sub": synth("tri", a=0.02, d=1.5, s=0.85, r=0.14, drive=1.8),
    "bass": synth("saw", 2, 5, sub=0.7, a=0.003, d=0.35, s=0.65, r=0.05, cut=300, env=2.4, decay=0.13, q=1.2, drive=1.6),
    "bass_round": synth("saw", 2, 4, sub=0.9, a=0.004, d=0.4, s=0.7, r=0.06, cut=210, env=2.0, decay=0.1, q=0.9, drive=2.4),
    "bass_hot": synth("saw", 3, 9, sub=0.6, a=0.002, d=0.18, s=0.7, r=0.025, cut=420, env=2.8, decay=0.08, q=2.2, drive=3.5),
    "drone": synth("saw", 5, 9, 0.5, sub=0.6, a=1.2, d=3, s=0.9, r=2.0, cut=170, env=0.8, decay=-2.5, q=1.4, drive=1.2),
    # Nappes et chœurs.
    "pad": synth("saw", 7, 13, 0.9, a=0.55, d=2, s=0.85, r=1.1, cut=620, env=1.2, decay=-1.6, q=0.8),
    "pad_warm": synth("soft", 5, 9, 0.8, a=0.7, d=2, s=0.9, r=1.4, cut=900),
    "pad_glass": synth("glass", 5, 7, 0.9, a=1.0, d=3, s=0.8, r=2.2, cut=5000),
    "strings": synth("saw", 7, 11, 0.9, a=0.28, d=2, s=0.9, r=0.8, cut=1900, env=0.5, decay=-1.0, vib=7),
    "wall": synth("saw", 7, 16, 0.95, a=0.02, d=0.8, s=0.75, r=0.25, cut=2100, env=0.8, decay=0.4, q=0.9),
    "choir": synth("ah", 6, 14, 0.8, a=0.3, d=2, s=0.9, r=0.9, vib=16, rate=4.8),
    "choir_oo": synth("oo", 6, 12, 0.8, a=0.45, d=2, s=0.9, r=1.1, vib=13, rate=4.5),
    "organ": synth("organ", 3, 4, 0.6, a=0.025, d=1, s=0.95, r=0.12, cut=5000),
    # Solistes.
    "lead": synth("saw", 3, 7, 0.4, a=0.03, d=0.6, s=0.8, r=0.3, cut=1300, env=0.9, decay=0.5, q=1.1, vib=13, glide=0.04),
    "lead_wide": synth("saw", 7, 12, 0.8, a=0.02, d=0.6, s=0.85, r=0.3, cut=2300, env=0.8, decay=0.4, q=0.9, vib=11, glide=0.03),
    "lead_hot": synth("pulse", 3, 9, 0.5, sub=0.2, a=0.006, d=0.3, s=0.8, r=0.12, cut=2400, env=1.2, decay=0.18, q=1.2,
                      vib=12, rate=5.8, glide=0.02, drive=1.5),
    "reed": synth("pulse", 2, 6, 0.3, a=0.035, d=0.4, s=0.85, r=0.12, cut=2300, q=0.9, vib=12, rate=5.0),
    "horn": synth("saw", 2, 3, 0.3, a=0.4, d=2, s=0.9, r=1.0, cut=330, env=0.9, decay=-0.8, q=0.8),
    "brass": synth("saw", 5, 10, 0.6, a=0.045, d=0.5, s=0.75, r=0.18, cut=520, env=1.7, decay=0.35, q=0.9, drive=1.3),
    # Séquences et accords courts.
    "pluck": synth("saw", 2, 8, 0.5, a=0.002, d=0.24, s=0.0, r=0.12, cut=480, env=2.9, decay=0.09, q=1.4),
    "pluck_soft": synth("tri", 2, 6, 0.6, a=0.003, d=0.3, s=0.0, r=0.15, cut=900, env=1.8, decay=0.1),
    "acid": synth("pulse", 2, 7, 0.4, a=0.002, d=0.16, s=0.15, r=0.04, cut=600, env=2.6, decay=0.07, q=3.0, drive=1.4),
    "dub": synth("saw", 4, 10, 0.5, a=0.003, d=0.16, s=0.0, r=0.1, cut=520, env=1.7, decay=0.1, q=1.6),
    "stab": synth("saw", 7, 15, 0.9, a=0.003, d=0.28, s=0.25, r=0.1, cut=1200, env=1.8, decay=0.12, q=1.1, drive=1.2),
    # Frappés, pincés, cloches.
    "piano": struck(piano, 1.0, 0.004),
    "piano_faux": struck(piano, 4.0, 0.005, out_of_tune),
    "guitar": struck(string(2600, 1.9), 2.0, 0.004),
    "box": struck(lambda f0, vel: [(1, 1, 0.55), (2.003, 0.1, 0.35), (6.27, 0.16 * vel, 0.12), (17.5, 0.04 * vel, 0.03)], 1.5, 0.0008),
    "glock": struck(lambda f0, vel: [(1, 1, 0.7), (2.76, 0.35 * vel, 0.3), (5.4, 0.16 * vel, 0.12)], 1.5, 0.0008),
    "bell": fm(3.5, 1.1, 0.35, 0.9),
    "gold": fm(2.0, 1.6, 0.09, 0.32, 0.12),
    "keys": fm(1.0, 1.1, 0.5, 0.75, 0.10, 3.0),
    "beep": synth("tri", a=0.006, d=1, s=1.0, r=0.03, cut=3000),
    "bleep": synth("tri", 2, 4, 0.9, a=0.002, d=0.06, s=0.0, r=0.03, cut=4000),
    # Percussions.
    "kick": drum(lambda: layers(thump(47, 6, 0.022, 0.14, 2.2), burst(0.012, 0.003, hp(1500), lp(8000), seed="k") * 0.25)),
    "kick_soft": drum(lambda: layers(thump(46, 3.2, 0.028, 0.15, 1.6), burst(0.01, 0.003, hp(800), lp(4000), seed="k") * 0.08)),
    "kick_hard": drum(lambda: layers(thump(50, 8, 0.02, 0.13, 4.0), burst(0.014, 0.004, hp(1800), lp(9000), seed="k") * 0.4)),
    "heart": drum(lambda: thump(42, 1.2, 0.03, 0.09, 1.2)),
    "snare": drum(lambda: gated_snare(185, 0.24, 7500)),
    "snare_big": drum(lambda: gated_snare(165, 0.42, 6500)),
    "snare_hard": drum(lambda: gated_snare(205, 0.16, 8500)),
    "clap": drum(clap),
    "rim": drum(lambda: layers(modal(1720, [(1, 0.6, 0.012), (0.53, 0.8, 0.018), (1.9, 0.25, 0.008)]),
                               burst(0.02, 0.004, hp(2000), lp(9000), seed="r") * 0.15)),
    "snap": drum(lambda: layers(modal(2300, [(1, 0.4, 0.01), (1.37, 0.3, 0.012)]),
                                burst(0.12, 0.022, hp(1600), lp(7000), seed="s") * 0.25)),
    "tick": drum(lambda: layers(modal(3100, [(1, 0.5, 0.006), (1.61, 0.3, 0.005)]),
                                burst(0.01, 0.002, hp(3000), lp(9000), seed="t") * 0.2)),
    "hat": drum(lambda: burst(0.12, 0.02, hp(7200, 4), lp(13500), seed="h")),
    "hat_open": drum(lambda: burst(0.4, 0.10, hp(6500, 4), lp(13000), seed="ho")),
    "shaker": drum(lambda: burst(0.12, 0.03, hp(4500), lp(10500), seed="sh", attack=0.02)),
    "crash": drum(lambda: burst(3.2, 0.75, hp(3200), lp(11000), seed="c") * 0.5),
    "boom": drum(lambda: layers(thump(38, 2.5, 0.06, 0.55, 1.8), burst(0.9, 0.2, hp(60), lp(420), seed="b") * 0.25)),
    "tom": lambda note, seconds, vel, before, light: layers(thump(hz(note), 0.9, 0.03, 0.16, 1.8),
                                                            burst(0.26, 0.12, hp(250), lp(3500), seed="tom") * 0.1),
    "clank": lambda note, seconds, vel, before, light: plate(hz(note), 0.35, note),
    "drip": lambda note, seconds, vel, before, light: drip(hz(note)),
    "train": train,
    "riser": riser,
}


# --- Partitions : lecture ---------------------------------------------------------

# Intervalles des accords ; à partir de cinq sons, les nappes laissent la fondamentale à la basse.
CHORDS = {
    "": (0, 4, 7), "m": (0, 3, 7), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "sus2": (0, 2, 7), "sus4": (0, 5, 7), "add9": (0, 4, 7, 2),
    "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "7sus4": (0, 5, 7, 10), "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9),
    "maj9": (0, 4, 7, 11, 2), "m9": (0, 3, 7, 10, 2), "7b9": (0, 4, 7, 10, 1), "maj7#11": (0, 4, 7, 11, 6),
}


def harmony(text, bar):
    """« Am9 F/A:2 G:2 » → [(début, durée, basse, sons)] en doubles croches ; un accord dure une mesure sauf « :temps »."""
    out, at = [], 0
    for token in text.split():
        name, _, beats = token.partition(":")
        name, _, bass = name.partition("/")
        root = name[: 2 if name[1:2] in ("#", "b") else 1]
        tones = tuple((pitch_class(root) + i) % 12 for i in CHORDS[name[len(root):]])
        length = int(float(beats) * 4) if beats else bar
        out.append((at, length, pitch_class(bass or root) % 12, tones))
        at += length
    return out


@lru_cache(64)
def voicings(chords, low, high):
    """Dispose les accords entre low et high en bougeant chaque voix le moins possible."""
    out, last = [], None
    for tones in chords:
        ranges = [range(low + (tone - low) % 12, high + 1, 12) for tone in tones[-4:]]

        def cost(chord):
            chord = sorted(chord)
            gaps = [b - a for a, b in zip(chord, chord[1:])]
            travel = abs(sum(chord) / len(chord) - (low + high) / 2) * (0.3 if last else 2)
            if last:
                travel += sum(min(abs(a - b) for b in last) for a in chord) + sum(min(abs(a - b) for a in chord) for b in last)
            return travel + sum(6 * (gap < 2) + 2 * max(0, gap - 7) for gap in gaps), chord

        last = min((sorted(option) for option in product(*ranges)), key=cost)
        out.append(last)
    return out


def melody(text, beats):
    """« A4:1 C5:.5 -:2 | … » → [(début, durée, note, note liée avant)] ; les barres de mesure sont vérifiées."""
    out, at, before = [], 0.0, None
    for token in text.replace("|", " | ").split():
        if token == "|":
            assert abs(at / beats - round(at / beats)) < 1e-6, f"mesure fausse après {at} temps : {text}"
            continue
        name, length = token.split(":")
        note = None if name == "-" else midi(name)
        if note is not None:
            out.append((at * 4, float(length) * 4, note, before))
        at, before = at + float(length), note
    return out, at


def spans(bars, bar):
    """« 1-4 9-12 » → [(début, fin)] en doubles croches."""
    for span in bars.split():
        first, _, last = span.partition("-")
        yield (int(first) - 1) * bar, int(last or first) * bar


def bass_note(symbol, bass, tones, low):
    """0 fondamentale, 3 tierce, 5 quinte, 7 septième, 8 octave : pris dans l'accord joué."""
    root = low + (bass - low) % 12
    if symbol in "08":
        return root + (12 if symbol == "8" else 0)
    target = {"3": 3.5, "5": 7, "7": 10.4}[symbol]
    return root + min(((tone - bass) % 12 for tone in tones), key=lambda i: abs(i - target))


HITS = {"X": 1.0, "x": 0.8, "o": 0.45}


def events(part, chords, beats):
    """Traduit une partie en notes : (début, durée, note, vélocité, note liée avant), en doubles croches."""
    bar, kind, score = beats * 4, part["kind"], part["score"].replace(" ", "")
    voiced = voicings(tuple(c[3] for c in chords), part["low"], part["high"])
    accents = part["accents"]
    for start, end in spans(part["bars"], bar):
        if kind == "mel":
            notes, total = melody(part["score"], beats)
            assert (end - start) % (total * 4) == 0, f"{part['inst']} {part['bars']} : {total} temps écrits"
            middle = sum(n[2] for n in notes) / len(notes)
            for turn, (at, length, note, before) in product(range(start, end, int(total * 4)), notes):
                yield turn + at, length, note + part["up"], min(1, 0.8 + (note - middle) / 40), before and before + part["up"]
            continue
        if kind == "hold":
            for (at, length, _, _), chord in zip(chords, voiced):
                if start <= at < end:
                    yield from ((at, length, note + part["up"], 0.8, None) for note in chord)
            continue
        for at in range(start, end):
            symbol = score[(at - start) % len(score)]
            if symbol in ".-":
                continue
            length = 1
            while at + length < end and score[(at + length - start) % len(score)] == "-":
                length += 1
            index = max(i for i, c in enumerate(chords) if c[0] <= at)
            accent = HITS.get(symbol) or int(accents[(at - start) % len(accents)]) / 9
            if kind == "hit":
                yield at, length, midi(part["tune"]), accent, None
            elif kind == "comp":
                yield from ((at, length, note + part["up"], accent, None) for note in voiced[index])
            elif kind == "bass":
                yield at, length, bass_note(symbol, chords[index][2], chords[index][3], part["low"]), accent, None
            else:
                octave, degree = divmod(int(symbol, 36), len(voiced[index]))
                yield at, length, voiced[index][degree] + 12 * octave + part["up"], accent, None


# --- Mixage -------------------------------------------------------------------------

def P(inst, kind, bars, score="", lv=-24.0, **options):
    """Une partie : instrument, écriture, mesures jouées, notes, niveau RMS (dB) et options de mixage.

    `open` automatise le filtre : ((mesures écoulées, …), (octaves, …)).
    """
    low = 31 if kind == "bass" else 55
    return {"inst": inst, "kind": kind, "bars": bars, "score": score, "lv": lv, "low": low, "high": low + 21, "up": 0,
            "accents": "9676", "tune": "C4", "rev": 0.15, "echo": None, "duck": 0.0, "side": 0.0, "hp": 0, "lp": 0,
            "loose": 0.0, "strum": 0.0, "swing": 0.0, "gate": 1.0, "open": ((0,), (0,)), "wow": None, "chorus": 0.0, **options}


@lru_cache(64)
def sound(inst, note, seconds, vel, before=None, light=0.0):
    """Une note stéréo ; le cache évite de recalculer celles qui reviennent."""
    return (INSTRUMENTS[inst](note, seconds, vel, before, light) * vel).astype(np.float32)


def play(part, chords, beats, step, n):
    """Joue une partie sur la boucle, avec ses effets propres, au niveau demandé."""
    if part["kind"] == "bed":
        stem = BEDS[part["inst"]](n).astype(np.float32)
    else:
        stem, dice, last = np.zeros((2, n), np.float32), rng(part["inst"], part["bars"]), (None, 0)
        bars = beats * 4
        for at, length, note, vel, before in events(part, chords, beats):
            last = (at, last[1] + 1 if at == last[0] else 0)
            late = dice.random() * part["loose"] + last[1] * part["strum"] + part["swing"] * (at % 2) * step / SR
            seconds = round(length * part["gate"] * step / SR, 3)
            light = round(4 * float(np.interp(at / bars, *part["open"]))) / 4
            add(stem, sound(part["inst"], note, seconds, round(vel, 2), before, light), int(at * step + late * SR))
    curves = [curve(part[key]) for key, curve in (("hp", hp), ("lp", lp)) if part[key]]
    if curves:
        stem = shape(stem, *curves)
    if part["wow"]:
        stem = warp(stem, *part["wow"])
    if part["chorus"]:
        stem = 0.75 * stem + part["chorus"] * warp(stem, 0.004, round(0.7 * n / SR))
    if part["side"]:
        stem = stem * pan(np.ones(1), part["side"])
    return stem * db(part["lv"] - level(stem))


def pump_curve(pattern, bars, bar, step, n):
    """Creux laissé par chaque grosse caisse : 1 sur le coup, 0 quand le son est revenu."""
    curve = np.zeros(n)
    t = times(0.45)
    dip = np.minimum(t / 0.004, 1) * np.exp(-((t / 0.17) ** 2))
    for start, end in spans(bars, bar):
        for at in range(start, end):
            if pattern[(at - start) % len(pattern)] in HITS:
                where = (at * step + np.arange(len(t))) % n
                curve[where] = np.maximum(curve[where], dip)
    return curve


def master(mix, target):
    """Compression lente, niveau visé puis écrêtage doux des pointes."""
    mix = shape(mix, hp(32), lp(15500, 4))
    f = np.fft.rfftfreq(mix.shape[1], 1 / SR)
    power = np.fft.irfft(np.fft.rfft((mix**2).mean(0)) * np.exp(-((f * 0.25) ** 2)), mix.shape[1])
    mix = mix * (np.maximum(power, power.max() * 1e-3) / power.mean()) ** -0.12
    mix = mix * db(target) / np.sqrt((mix**2).mean())
    knee, top = 0.56, 0.79  # le codeur Vorbis dépasse d'environ 1 dB
    over = np.maximum(np.abs(mix) - knee, 0)
    return np.sign(mix) * (np.minimum(np.abs(mix), knee) + (top - knee) * np.tanh(over / (top - knee)))


def step_size(bpm):
    """Durée d'une double croche en échantillons, arrondie à un nombre que la FFT aime (facteurs ≤ 7)."""
    size = round(SR * 15 / bpm)
    while True:
        rest = size
        for factor in (2, 3, 5, 7):
            while rest % factor == 0:
                rest //= factor
        if rest == 1:
            return size
        size += 1


def render(track):
    """Mixe toutes les parties d'un morceau sur une boucle stéréo."""
    beats = track.get("beats", 4)
    bar, step = beats * 4, step_size(track["bpm"])
    n = track["bars"] * bar * step
    chords = harmony(track["chords"], bar)
    assert sum(c[1] for c in chords) == track["bars"] * bar, "la grille ne couvre pas le morceau"
    pump = pump_curve(*track["pump"], bar, step, n) if "pump" in track else None
    dry, wet = np.zeros((2, n), np.float32), np.zeros((2, n), np.float32)
    for part in track["parts"]:
        stem = play(part, chords, beats, step, n)
        if part["duck"]:
            stem = stem * (1 - part["duck"] * pump)
        if part["echo"]:
            steps, feedback, amount = part["echo"]
            stem = stem + amount * echo(stem, steps * step / SR, feedback)
        dry += stem
        wet += stem * part["rev"]
    rt, bright = track["room"]
    return master(dry + reverb(shape(wet, hp(200), lp(7500, 1)), rt, bright), track.get("level", -17))


# --- Les douze morceaux -----------------------------------------------------------
#
# Thème d'Inès : cinq notes, la do ré sol — mi (degrés 6 1 2 5 3). Toujours le même dessin,
# seule l'harmonie change la lumière : mineur dans la ville, majeur dans le souvenir et le final.

# Lignes jouées par plusieurs instruments.
THEME = """A4:1 C5:1 D5:1.5 G5:.5 | E5:3 -:1 | A4:1 C5:1 D5:1.5 G5:.5 | A5:2.5 G5:.5 E5:1 |
    C6:1.5 B5:.5 A5:1 G5:1 | E5:1.5 G5:.5 D5:2 | A4:1 C5:1 D5:1.5 E5:.5 | C5:4"""
TITLE_PEAK = "A4:1 C5:1 D5:1.5 G5:.5 | E5:2 D5:2 | G4:1 B4:1 D5:1.5 C5:.5 | B4:1 A4:3"
TOWER = """C#5:1 E5:1 F#5:1 B5:1 | G#5:3 F#5:1 | B4:1 D#5:1 F#5:1 B5:1 | G#5:3 E5:1 |
    E5:1 G5:1 A5:1 D6:1 | B5:4 | F#5:1 A5:1 B5:1 E6:1 | C#6:2 B5:2"""
BROKEN = "A4:1 C5:1 D5:1 G5:1 | Eb5:4 | G4:1 Bb4:1 C5:1 F5:1 | Db5:4 | F4:1 Ab4:1 Bb4:1 Eb5:1 | B4:4 |"
ZENITH_END = BROKEN + "A4:1 C5:1 D5:1 G5:1 | E5:2 D5:2 | C6:1.5 B5:.5 A5:2 | A5:1 G5:1 E5:1 C5:1 | D5:2 C5:2 | B4:3 -:1"
RIFF = "C2:.5 C2:.25 C2:.25 Eb2:.5 C2:.5 F#2:.5 F2:.5 Eb2:.5 Db2:.5 | C2:.5 C2:.25 C2:.25 Eb2:.5 C2:.5 Bb1:.5 B1:.5 C2:1 |"
RIFF_REPLY = "C2:.5 C2:.25 C2:.25 Db2:.5 C2:.5 F2:.5 Eb2:.5 Db2:.5 C2:.5 | C2:.5 C2:.25 C2:.25 Eb2:.5 C2:.5 Bb1:.5 B1:.5 C2:1 |"
RIFF_CLIMB = "F1:.5 F1:.25 F1:.25 Ab1:.5 F1:.5 C2:.5 Bb1:.5 Ab1:1 | Db2:.5 Db2:.25 Db2:.25 F2:.5 Db2:.5 Ab1:.5 C2:.5 Db2:1 |"
RIFF_TURN = "Ab1:.5 Ab1:.25 Ab1:.25 C2:.5 Ab1:.5 Eb2:.5 C2:.5 Ab1:1 | G1:.5 G1:.25 G1:.25 B1:.5 G1:.5 D2:.5 F2:.5 Ab2:.5 G2:.5"
CORRUPT = "C4:2 Eb4:2 | F4:3 Bb4:1 | Gb4:4 | F4:2 Eb4:2 | Ab4:2 C5:2 | Ab4:3 F4:1 | Eb4:3 C4:1 | D4:2 B3:2"

TRACKS = {
    # Nocturne : le thème sur fond de pluie, puis la ville entière s'allume, puis tout se retire.
    "title": {
        "bpm": 72, "bars": 20, "room": (3.8, 1.0), "pump": ("x.......x.......", "9-16"),
        "chords": """Am9 Fmaj9 Cadd9 Gadd9  Am9 Fmaj7 C/E Gadd9  Fmaj7 Em7 Dm9 E7sus4:2 E7:2
                     Fmaj7 G Em7 Am7  Dm9 Fmaj9 E7sus4 E7""",
        "parts": [
            P("rain", "bed", "1-20", lv=-43, rev=0),
            P("pad", "hold", "1-20", lv=-24.5, rev=0.45, duck=0.3, hp=140),
            P("choir", "hold", "13-16", lv=-25, rev=0.6, hp=200, low=60, high=81),
            P("sub", "bass", "1-8 17-20", "0---------------", lv=-25, rev=0),
            P("bass", "bass", "9-12", "0.0.0.0.0.0.0.5.", lv=-22, rev=0.03, duck=0.4),
            P("bass", "bass", "13-16", "0.000.000.000.80", lv=-20.5, rev=0.03, duck=0.5),
            P("pluck", "arp", "1-12", "0.1.2.3.4.3.2.1.",
              lv=-28, rev=0.35, echo=(3, 0.5, 0.7), side=-0.25, open=((0, 4, 12), (-1.25, -0.5, 0.75))),
            P("pluck", "arp", "13-20", "0123432112343210",
              lv=-27, rev=0.3, echo=(3, 0.45, 0.6), duck=0.3, open=((12, 16, 20), (0.75, 0.75, -2))),
            P("bell", "arp", "1-4", "........6.......", lv=-31, rev=0.7, echo=(6, 0.5, 0.8), side=0.3),
            P("lead", "mel", "5-12", """A4:1 C5:1 D5:1.5 G5:.5 | E5:3 -:1 | A4:1 C5:1 D5:1.5 G5:.5 | A5:2 G5:1 D5:1 |
                C6:1.5 B5:.5 A5:1 G5:1 | E5:1.5 G5:.5 B4:2 | A4:1 C5:1 D5:1.5 G5:.5 | E5:3 -:1""", lv=-20.5, rev=0.4, echo=(6, 0.4, 0.35)),
            P("lead_wide", "mel", "13-16", TITLE_PEAK, up=12, lv=-19.5, rev=0.4, echo=(6, 0.4, 0.3), duck=0.15),
            P("lead", "mel", "13-16", TITLE_PEAK, lv=-25, rev=0.3),
            P("box", "mel", "17-20", "A5:1 C6:1 D6:2 | -:4 | A5:1 B5:1 D6:2 | -:4", lv=-26, rev=0.7, echo=(6, 0.55, 0.6)),
            P("kick_soft", "hit", "9-12", "x.......x.....o.", lv=-23, rev=0.04),
            P("kick", "hit", "13-16", "x.....x.x.......", lv=-20.5, rev=0.05),
            P("snare_big", "hit", "13-16", "........X.......", lv=-22, rev=0.3),
            P("hat", "hit", "9-16", "o.x.o.x.o.x.o.xo", lv=-40.5, side=0.2, lp=10000),
            P("tom", "hit", "12", "............x.x.", tune="A2", lv=-26, rev=0.4),
            P("tom", "hit", "16", "........x..x..x.", tune="E2", lv=-24, rev=0.4),
            P("riser", "hit", "12", "........x-------", lv=-34, rev=0.3),
            P("crash", "hit", "13 17", "x...............", lv=-34, rev=0.4),
        ],
    },
    # Le souvenir : une valse de boîte à musique. Le ressort s'épuise avant la dernière note.
    "souvenir": {
        "bpm": 88, "beats": 3, "bars": 28, "level": -18, "room": (2.6, 1.0),
        "chords": """Fmaj7 C/E Dm7 G7sus4  Fmaj7 C/E Dm7 Am7 Fmaj7 C/E Dm7 G7sus4
                     Fmaj7 C/E Am7 Em7 Fmaj7 Fm6 C/G G7sus4  Fmaj7 C/E Dm7 Am7 Fmaj7 Fm6 Cadd9:6""",
        "parts": [
            P("breeze", "bed", "1-28", lv=-36, rev=0),
            P("pad_warm", "hold", "1-28", lv=-22.5, rev=0.35, hp=130, low=52, high=74),
            P("strings", "hold", "13-28", lv=-31.5, rev=0.45, hp=250, low=60, high=81, lp=4000),
            P("sub", "bass", "1-28", "0-----------", lv=-27.5, rev=0),
            P("guitar", "bass", "5-20", "0---------..", lv=-28, rev=0.25, low=40, loose=0.012),
            P("guitar", "comp", "5-20", "....x---x---", lv=-30, rev=0.3, low=57, high=74, strum=0.014, loose=0.01, side=-0.2),
            P("box", "arp", "1-20", "0.1.2.3.2.1.", lv=-28, rev=0.3, up=12, wow=(0.0012, 31), loose=0.006, side=0.15),
            P("box", "arp", "21-23", "0.....2.....", lv=-31, rev=0.35, up=12, wow=(0.0012, 31), loose=0.02, side=0.15),
            P("box", "mel", "5-12", """A4:1 C5:1 D5:1 | G5:1 E5:2 | A4:1 C5:1 D5:1 | G5:1 A5:2 |
                C6:1.5 B5:.5 A5:1 | G5:1 E5:2 | D5:1 E5:1 F5:1 | G5:1 D5:2""", lv=-21, rev=0.35, up=12, wow=(0.0012, 31), loose=0.008),
            P("box", "mel", "13-20", """A4:1 C5:1 D5:1 | G5:1 E5:2 | A4:1 C5:1 D5:1 | A5:1 G5:2 |
                C6:1.5 B5:.5 A5:1 | Ab5:1.5 G5:.5 D5:1 | E5:1 D5:1 C5:1 | D5:3""", lv=-21, rev=0.35, up=12, wow=(0.0012, 31), loose=0.008),
            P("box", "mel", "21-28", "A4:1.1 C5:1.2 D5:1.4 G5:1.7 E5:2.6 A4:2.2 C5:2.7 D5:3 -:8.1",
              lv=-22.5, rev=0.5, up=12, wow=(0.0016, 31)),
            P("reed", "mel", "13-20", "A4:3 | G4:3 | G4:3 | G4:3 | A4:3 | Ab4:3 | G4:3 | F4:3", lv=-28, rev=0.4, lp=2500, side=-0.3),
        ],
    },
    # Le port : une corne de brume, une guitare au loin, la pluie sur la tôle.
    "quai": {
        "bpm": 64, "bars": 16, "level": -18, "room": (4.6, 0.9),
        "chords": "Dm9:8 Bbmaj9:8 Gm9:8 Am7:8 Dm9:8 Bbmaj7:8 Gm9:8 A7sus4:6 A7:2",
        "parts": [
            P("rain", "bed", "1-16", lv=-38, rev=0),
            P("hum", "bed", "1-16", lv=-40, rev=0),
            P("pad", "hold", "1-16", lv=-25, rev=0.5, hp=150, lp=5000),
            P("pad_glass", "hold", "1-16", lv=-31, rev=0.6, low=67, high=88),
            P("drone", "bass", "1-16", "0-------------------------------", lv=-23.5, rev=0.1),
            P("bass_round", "bass", "1-16", "0.....0...0.....0.......0...5...", lv=-24, rev=0.08, lp=900),
            P("horn", "hit", "1", "x-----------....", tune="D3", lv=-25, rev=0.8, side=-0.4),
            P("horn", "hit", "9", "x---------......", tune="D3", lv=-24, rev=0.8, side=0.4),
            P("horn", "hit", "9", "x---------......", tune="A2", lv=-25, rev=0.8, side=0.4),
            P("pluck", "arp", "1-16", "0...2...1...3...", lv=-31, rev=0.4, echo=(3, 0.55, 0.9), side=0.35, lp=3500),
            P("guitar", "mel", "1-8", """-:2 D4:.5 F4:.5 G4:1 | C5:1.5 A4:2.5 | -:3 F4:.5 G4:.5 | A4:1 F4:3 |
                -:2 D4:.5 F4:.5 G4:1 | D5:1.5 Bb4:2.5 | A4:1.5 G4:.5 E4:2 | C4:1 E4:3""",
              lv=-20.5, rev=0.55, echo=(6, 0.5, 0.5), chorus=0.5, loose=0.015, side=-0.15),
            P("guitar", "mel", "11-16", """D5:1 C5:.5 A4:.5 F4:2 | -:4 | Bb4:1 A4:.5 F4:.5 D4:2 | -:4 | E4:1 G4:1 A4:2 | D5:2 C#5:2""",
              lv=-20.5, rev=0.55, echo=(6, 0.5, 0.5), chorus=0.5, loose=0.015, side=-0.15),
            P("clank", "hit", "1-16", "......................x.............................o...........", tune="D5",
              lv=-27.5, rev=0.9, echo=(5, 0.45, 0.5), side=0.6),
            P("clank", "hit", "5-16", "..........................................x.....................", tune="A4",
              lv=-28.5, rev=0.9, side=-0.6),
            P("heart", "hit", "1-16", "x...............................", lv=-25, rev=0.5),
        ],
    },
    # Le quartier : une pulsation tranquille, des accords de piano électrique, un thème qui sourit.
    "neons": {
        "bpm": 100, "bars": 28, "room": (2.2, 0.9), "pump": ("x...x...x...x...", "1-24"),
        "chords": """Gmaj9 A6 F#m7 Bm9 Gmaj9 A6 Dadd9 D/F#  Gmaj9 A6 F#m7 Bm9 Gmaj9 A6 Dadd9 D/F#
                     Em9 F#m7 Gmaj7 A6 Em9 F#m7 Gmaj9 A7sus4  Bm9 Bm9/A Gmaj9 A7sus4:2 A7:2""",
        "parts": [
            P("vinyl", "bed", "1-28", lv=-48, rev=0),
            P("pad", "hold", "1-28", lv=-28, rev=0.3, duck=0.55, hp=220),
            P("keys", "comp", "1-16 25-28", "x-----x---.x----..x---x-----x---",
              lv=-23.5, rev=0.2, chorus=0.35, duck=0.2, low=57, high=78, strum=0.006),
            P("keys", "comp", "17-24", "x-------....x---", lv=-24.5, rev=0.25, chorus=0.35, duck=0.2, low=57, high=78, strum=0.006),
            P("bass", "bass", "1-16", "0..0..0...8.0.7.0..0..0.0.5.7.8.", lv=-20.5, rev=0.02, duck=0.35),
            P("bass_round", "bass", "17-24", "0..0..0...0.5.8.", lv=-21, rev=0.02, duck=0.35),
            P("sub", "bass", "25-28", "0---------------", lv=-23, rev=0),
            P("pluck_soft", "arp", "1-8 25-28", "0.2.3.5.2.3.5.7.",
              lv=-27, rev=0.3, echo=(3, 0.45, 0.7), side=0.3, open=((0, 8, 24, 28), (-0.75, 0.5, -1.5, 1.25))),
            P("pluck", "arp", "9-24", "0.23.52.3.50.23.",
              lv=-28.5, rev=0.25, echo=(3, 0.45, 0.7), side=-0.3, duck=0.3, up=12, open=((8, 16, 24), (-1, 0.5, -0.5))),
            P("lead", "mel", "9-16", """
                B4:.75 D5:.75 E5:1 A5:1.5 | F#5:2 E5:.5 C#5:.5 A4:1 | A4:.75 C#5:.75 E5:1 F#5:1.5 | D5:2 C#5:.5 B4:.5 F#4:1 |
                B4:.75 D5:.75 E5:1 A5:1.5 | B5:1.5 A5:.5 F#5:1 E5:1 | F#5:1.5 E5:.5 D5:2 | -:4""", lv=-21.5, rev=0.25, echo=(3, 0.4, 0.3)),
            P("bell", "mel", "17-24", """G5:1.5 F#5:.5 E5:1 B4:1 | A4:3 -:1 | F#5:1.5 E5:.5 D5:1 B4:1 | C#5:3 -:1 |
                G5:1.5 F#5:.5 E5:1 B5:1 | A5:2 E5:2 | F#5:1 D5:1 B4:1 A4:1 | D5:2 E5:2""", lv=-23, rev=0.35, echo=(3, 0.45, 0.45)),
            P("choir_oo", "hold", "17-24", lv=-27, rev=0.5, duck=0.2, low=60, high=81),
            P("kick", "hit", "1-24", "x...x...x...x...", lv=-21, rev=0.02),
            P("snare", "hit", "1-16", "....x.......x..o", lv=-24.5, rev=0.12),
            P("clap", "hit", "17-24", "....x.......x...", lv=-28, rev=0.2),
            P("hat_open", "hit", "1-24", "..x...x...x...x.", lv=-40.5, side=0.2, lp=9500),
            P("shaker", "hit", "5-24", "oxoXoxoXoxoXoxoX", lv=-42.5, side=-0.3, swing=0.12, lp=8500),
            P("rim", "hit", "25-28", "x..x..x...x.x...", lv=-33, rev=0.4, echo=(3, 0.4, 0.4)),
            P("tom", "hit", "24", "..........x.x.x.", tune="B2", lv=-27, rev=0.3),
            P("riser", "hit", "28", "x---------------", lv=-36, rev=0.3),
            P("crash", "hit", "1 17", "x...............", lv=-37, rev=0.4),
        ],
    },
    # Ligne Zéro : dub lent. Un mélodica joue le thème dans le tunnel, une rame passe sans s'arrêter.
    "metro": {
        "bpm": 70, "bars": 16, "room": (3.4, 0.8), "pump": ("x.........x.....", "1-16"),
        "chords": "Cm7:16 Fm9:8 Cm7:8 Abmaj7:8 Fm7:8 Cm7:8 Dm7b5 G7b9",
        "parts": [
            P("hum", "bed", "1-16", lv=-36, rev=0),
            P("pad", "hold", "1-16", lv=-29, rev=0.5, hp=180, lp=3000, duck=0.3),
            P("bass_round", "mel", "1-8", """C2:.75 -:.25 C2:.5 G1:.5 -:.5 Bb1:.5 C2:1 | -:1 Eb2:.5 F2:.5 Eb2:.5 C2:.5 Bb1:.5 G1:.5 |
                C2:.75 -:.25 C2:.5 G1:.5 -:.5 Bb1:.5 C2:1 | -:1.5 G2:.5 F2:.5 Eb2:.5 C2:1 |
                F1:.75 -:.25 F1:.5 C2:.5 -:.5 Eb2:.5 F2:1 | -:1 C2:.5 Eb2:.5 C2:.5 Ab1:.5 G1:.5 F1:.5 |
                C2:.75 -:.25 C2:.5 G1:.5 -:.5 Bb1:.5 C2:1 | -:1 Eb2:.5 F2:.5 Eb2:.5 C2:.5 Bb1:.5 G1:.5""", lv=-19, rev=0.03, lp=1800),
            P("bass_round", "mel", "9-16", """Ab1:.75 -:.25 Ab1:.5 Eb2:.5 -:.5 C2:.5 Eb2:1 | -:1 G1:.5 Ab1:.5 C2:.5 Eb2:.5 C2:.5 Ab1:.5 |
                F1:.75 -:.25 F1:.5 C2:.5 -:.5 Eb2:.5 F2:1 | -:1 C2:.5 Eb2:.5 C2:.5 Ab1:.5 G1:.5 F1:.5 |
                C2:.75 -:.25 C2:.5 G1:.5 -:.5 Bb1:.5 C2:1 | -:1.5 G2:.5 F2:.5 Eb2:.5 C2:1 |
                D2:.75 -:.25 D2:.5 Ab1:.5 -:.5 F1:.5 Ab1:1 | G1:.75 -:.25 G1:.5 B1:.5 -:.5 D2:.5 B1:1""", lv=-19, rev=0.03, lp=1800),
            P("dub", "comp", "1-16", "...x......x.....",
              lv=-23.5, rev=0.35, open=((0, 4, 8, 11, 16), (-0.5, 0.75, -0.25, 1.25, -0.5)), echo=(3, 0.62, 0.9), low=60, high=79, hp=250),
            P("reed", "mel", "5-12", """C5:.5 Eb5:.5 F5:1 Bb5:.5 G5:1.5 | -:4 | -:2 Eb5:.5 C5:.5 Bb4:1 | G4:3 -:1 |
                C5:.5 Eb5:.5 F5:1 Bb5:.5 G5:1.5 | -:4 | Ab5:1 G5:.5 F5:.5 C5:2 | -:4""",
              lv=-22, rev=0.5, echo=(6, 0.55, 0.7), side=0.15, lp=4500),
            P("reed", "mel", "15-16", "F5:1 Eb5:.5 D5:.5 Ab4:2 | B4:1 G4:3", lv=-23, rev=0.5, echo=(6, 0.55, 0.7), side=0.15, lp=4500),
            P("kick_soft", "hit", "1-16", "x.........x.....", lv=-21, rev=0.03),
            P("rim", "hit", "1-16", "....x.......x...", lv=-25, rev=0.6, echo=(3, 0.5, 0.35)),
            P("hat", "hit", "3-16", "..x...x...x..ox.", lv=-39.5, swing=0.2, side=0.25, lp=9000),
            P("shaker", "hit", "9-16", "o.x.o.x.o.x.o.x.", lv=-42.5, swing=0.2, side=-0.3, lp=8000),
            P("clank", "hit", "1-16", ".......x......................o.", tune="G4", lv=-25, rev=0.8, echo=(3, 0.6, 0.6), side=-0.5),
            P("clank", "hit", "3-16", "..............o...........................x.....................", tune="C5",
              lv=-26, rev=0.9, side=0.6),
            P("drip", "hit", "1-16", "...................x.........................x..................", tune="C6",
              lv=-27, rev=0.9, echo=(3, 0.55, 0.8), side=0.3),
            P("train", "hit", "12-14", "x-----------------------------------------------", lv=-29, rev=0.35),
            P("boom", "hit", "1 9", "x...............", lv=-26, rev=0.5),
        ],
    },
    # Saint-Lazare : tout s'accorde sur le si du moniteur. Il flanche à la mesure 13, se tait à la 15.
    "hopital": {
        "bpm": 60, "bars": 16, "level": -18, "room": (3.6, 1.2),
        "chords": "Em9:8 Cmaj7:8 Am9:8 F#m7b5 B7sus4 Gmaj7:8 Cmaj7#11:8 Am6 Fmaj7#11 Esus2:8",
        "parts": [
            P("hum", "bed", "1-16", lv=-37, rev=0),
            P("pad_glass", "hold", "1-16", lv=-26, rev=0.5, low=62, high=83),
            P("pad", "hold", "5-14", lv=-28, rev=0.5, hp=160, lp=2500, low=52, high=73),
            P("choir_oo", "hold", "9-12", lv=-27, rev=0.7, low=62, high=81),
            P("sub", "bass", "1-14", "0---------------", lv=-28, rev=0),
            P("beep", "hit", "1-12", "x...x...x...x...", tune="B5", gate=0.45, lv=-23.5, rev=0.35, side=0.35),
            P("beep", "hit", "13-14 16", "x...x.....x.x...x.x.......x.....", tune="B5", gate=0.45, lv=-23.5, rev=0.35, side=0.35),
            P("heart", "hit", "1-13", "x.o.............", lv=-24, rev=0.15),
            P("piano_faux", "bass", "1-14", "0.......5.......", lv=-25, rev=0.3, low=40, loose=0.02),
            P("piano_faux", "mel", "1-8", """E4:1 G4:1 A4:1 D5:1 | B4:4 | -:1 E4:1 G4:1 A4:1 | F#4:4 |
                E4:1 G4:1 A4:1 D5:1 | C5:2 B4:2 | A4:1 F#4:1 C5:2 | B4:4""", lv=-20, rev=0.4, echo=(6, 0.35, 0.25), loose=0.02),
            P("piano_faux", "mel", "9-16", """B4:1 D5:1 E5:1 A5:1 | F#5:4 | E5:1 D5:1 B4:1 G4:1 | F#4:4 |
                E4:1 G4:1 A4:1 D5:1 | -:4 | -:4 | E4:2 F4:2""", lv=-20, rev=0.4, echo=(6, 0.35, 0.25), loose=0.02),
            P("glock", "mel", "9-12", "-:4 | -:2 B5:1 F#5:1 | -:4 | -:2 G5:1 F#5:1", lv=-31, rev=0.8, echo=(6, 0.5, 0.6), side=-0.4),
        ],
    },
    # La Nef : un choral à quatre voix. Le thème y change de couleur (mi bécarre) comme sous un vitrail.
    "nef": {
        "bpm": 66, "bars": 16, "room": (5.2, 1.0),
        "chords": """Gm Ebmaj7:2 Bb/D:2 Cm7:2 Gm/Bb:2 Dsus4:2 D:2  Gm C/G Ebmaj7:2 F:2 Gsus4:2 G:2
                     Ebmaj7 Bb/D Cm9 D7sus4:2 D7:2  Gm Ebmaj7 Cm7:2 D7sus4:2 D7""",
        "parts": [
            P("organ", "hold", "1-16", lv=-23.5, rev=0.4, low=55, high=74, chorus=0.25),
            P("organ", "bass", "1-16", "0-------0-------", lv=-23, rev=0.25, low=31, lp=1500),
            P("sub", "bass", "9-16", "0-------0-------", lv=-26, rev=0),
            P("organ", "mel", "1-8", """G4:1 Bb4:1 C5:1 F5:1 | D5:4 | C5:1 D5:1 Eb5:1 D5:1 | G4:2 F#4:2 |
                G4:1 Bb4:1 C5:1 F5:1 | E5:4 | D5:1 Eb5:1 C5:1 A4:1 | C5:2 B4:2""", lv=-20.5, rev=0.4, chorus=0.3),
            P("choir_oo", "hold", "5-8", lv=-25, rev=0.6, low=60, high=79),
            P("choir", "hold", "9-16", lv=-23.5, rev=0.6, low=57, high=77),
            P("choir", "mel", "9-16", """G5:1.5 F5:.5 D5:2 | F5:1.5 D5:.5 Bb4:2 | Eb5:1.5 D5:.5 G4:2 | A4:1 C5:1 D5:1 F#5:1 |
                G5:1 Bb5:1 C6:1 F6:1 | D6:3 C6:1 | Bb5:1 G5:1 A5:1 G5:1 | F#5:3 -:1""", lv=-19.5, rev=0.55),
            P("organ", "mel", "13-16", "G4:1 Bb4:1 C5:1 F5:1 | D5:3 C5:1 | Bb4:1 G4:1 A4:1 G4:1 | F#4:3 -:1", lv=-24, rev=0.4),
            P("bleep", "arp", "1-16", "0.4.2.6.3.7.5.1.", lv=-33, rev=0.5, up=24, echo=(3, 0.5, 0.8), side=0.5),
            P("bleep", "arp", "5-16", ".5.1.7.3.6.2.4.0", lv=-34, rev=0.5, up=24, echo=(5, 0.5, 0.8), side=-0.5),
            P("pluck", "arp", "9-16", "0012001300120031", lv=-28, rev=0.3, low=43, high=62, open=((8, 13, 16), (-1.25, 0.5, -0.5))),
            P("bell", "hit", "1 5 9 13", "x...............", tune="G4", lv=-28, rev=0.8),
            P("glock", "mel", "6", "-:1 G5:.5 C6:.5 E6:2", lv=-30, rev=0.8, echo=(4, 0.5, 0.6), side=0.4),
            P("glock", "mel", "8", "-:2 G5:.5 B5:.5 D6:1", lv=-30, rev=0.8, echo=(4, 0.5, 0.6), side=-0.4),
            P("boom", "hit", "1-16", "x...............................................................", lv=-24, rev=0.5),
            P("heart", "hit", "9-16", "x.......o.......", lv=-25, rev=0.1),
        ],
    },
    # Tour Phare : arpèges dorés, tic-tac de montre de luxe. Le thème y est trop parfait, puis glisse hors du ton.
    "tour": {
        "bpm": 96, "bars": 24, "room": (3.0, 1.3), "pump": ("x.......x.......", "5-24"),
        "chords": """Emaj9:8 F#/E:8 D#m7 G#m7 C#m9 F#sus4:2 F#:2  Emaj9 D#m7 G#m9 C#m9 Cmaj7#11:8 Dmaj9 B7sus4
                     Emaj9:8 F#/E:8 C#m9 D#m7 Emaj9 B7sus4""",
        "parts": [
            P("pad_glass", "hold", "1-24", lv=-25.5, rev=0.4, low=62, high=83, duck=0.2),
            P("strings", "hold", "9-24", lv=-26.5, rev=0.45, hp=200, duck=0.25, low=57, high=78),
            P("gold", "arp", "1-24", "0241352463542631",
              lv=-24, rev=0.25, echo=(3, 0.45, 0.45), up=12, accents="9669669666966966", side=-0.25),
            P("gold", "arp", "5-24", "..4...5...6...7.", lv=-29.5, rev=0.4, echo=(5, 0.5, 0.8), up=12, side=0.5),
            P("bass_round", "bass", "1-24", "0-------....5.8.", lv=-22.5, rev=0.05, duck=0.2),
            P("glock", "mel", "9-16", TOWER, lv=-22, rev=0.4, echo=(6, 0.4, 0.4)),
            P("lead", "mel", "9-16", TOWER, lv=-26, rev=0.4, lp=3500),
            P("glock", "mel", "17-24", """-:4 | -:2 G#5:1 F#5:1 | A#5:3 F#5:1 | C#5:4 |
                E5:1 D#5:1 B4:2 | C#5:1 A#4:1 F#4:2 | G#4:4 | -:4""", lv=-23.5, rev=0.5, echo=(6, 0.45, 0.5)),
            P("choir_oo", "hold", "13-16", lv=-27, rev=0.6, low=62, high=81),
            P("kick_soft", "hit", "5-24", "x.......x.x.....", lv=-23.5, rev=0.03),
            P("snap", "hit", "5-24", "....x.......x...", lv=-29, rev=0.35),
            P("tick", "hit", "1-24", "x.o.x.o.x.o.x.o.", lv=-39, rev=0.15, side=0.4),
            P("hat", "hit", "9-24", "..o.x.o...o.x.oo", lv=-42.5, side=-0.3, lp=10000),
        ],
    },
    # Combat : le thème en croches, à pleine vitesse.
    "battle": {
        "bpm": 146, "bars": 32, "level": -16, "room": (1.6, 0.9), "pump": ("x...x...x...x...", "1-24"),
        "chords": "Em:8 C D Em:8 C B7  Em:8 C D Em:8 C B7  Am:8 Em:8 C D B7sus4 B7  C D Em G Am C B7sus4 B7",
        "parts": [
            P("bass_hot", "bass", "1-16", "0080008000800087", lv=-19.5, rev=0.02, duck=0.35, gate=0.8, accents="9687"),
            P("bass_hot", "bass", "17-24", "0.000.000.000.80", lv=-19.5, rev=0.02, duck=0.35, gate=0.8, accents="9687"),
            P("bass_hot", "bass", "25-32", "0.....0.....0...", lv=-20, rev=0.05, gate=0.9),
            P("stab", "comp", "1-16", "x..x..x.....x.x.", lv=-25.5, rev=0.15, gate=0.9, duck=0.25),
            P("wall", "hold", "17-24", lv=-25, rev=0.25, duck=0.5, hp=200),
            P("brass", "mel", "1-8", """
                E4:.75 E4:.75 G4:1 A4:.5 G4:1 | E4:.75 D4:.75 E4:2.5 | E4:.75 E4:.75 G4:1 A4:.5 G4:1 | F#4:.75 E4:.75 D4:2.5 |
                E4:.75 E4:.75 G4:1 A4:.5 B4:1 | D5:.75 B4:.75 A4:.5 G4:2 | C5:1.5 B4:1.5 G4:1 | F#4:1.5 A4:1.5 B4:1""",
              lv=-20, rev=0.15, echo=(3, 0.35, 0.25)),
            P("lead_hot", "mel", "9-16", """
                E5:.5 G5:.5 A5:.5 D6:1 B5:1.5 | -:.5 B5:.5 A5:.5 G5:.5 A5:1 E5:1 | E5:.5 G5:.5 A5:.5 D6:1 C6:1.5 | B5:1 A5:1 F#5:1 D5:1 |
                E5:.5 G5:.5 A5:.5 D6:1 B5:1.5 | -:.5 B5:.5 D6:.5 E6:1.5 D6:1 | C6:1 B5:.5 G5:1.5 E5:1 | F#5:1 A5:1 D#6:2""",
              lv=-19, rev=0.2, echo=(3, 0.4, 0.3)),
            P("lead_wide", "mel", "17-24", """C6:1.5 B5:.5 A5:2 | E5:1 A5:1 B5:1 C6:1 | B5:3 G5:1 | E5:3 -:1 |
                E6:1.5 D6:.5 C6:2 | D6:1.5 C6:.5 A5:2 | B5:2 E6:2 | D#6:3 -:1""", lv=-19, rev=0.25, echo=(3, 0.35, 0.2)),
            P("acid", "arp", "9-16", "0123210321032130", lv=-29, rev=0.15, echo=(3, 0.4, 0.4), side=0.3, duck=0.3),
            P("acid", "arp", "25-32", "0312031203120312",
              lv=-24.5, rev=0.2, echo=(3, 0.45, 0.6), accents="9558", open=((24, 32), (-1.5, 1.5))),
            P("brass", "comp", "25-32", "x-----x-----x---", lv=-23.5, rev=0.25, low=48, high=69),
            P("kick_hard", "hit", "1-16", "x...x...x...x...", lv=-19.5, rev=0.02),
            P("kick_hard", "hit", "17-24", "x.....x.x.x.....", lv=-19.5, rev=0.02),
            P("kick_hard", "hit", "25-32", "x.....x.....x...", lv=-20, rev=0.05),
            P("snare_hard", "hit", "1-24", "....x.......x..o", lv=-22, rev=0.08),
            P("snare_hard", "hit", "25-30", "............x...", lv=-23, rev=0.15),
            P("snare_hard", "hit", "31-32", "x...x...x...x...x.x.x.x.xxxxXXXX", lv=-23, rev=0.1),
            P("hat", "hit", "1-32", "x.o.x.o.x.o.x.oo", lv=-38.5, side=0.2, lp=10000),
            P("hat_open", "hit", "9-24", "..x...x...x...x.", lv=-38.5, side=-0.2, lp=10000),
            P("tom", "hit", "8 16 24", "........x.xx....", tune="E3", lv=-24, rev=0.15, side=-0.3),
            P("tom", "hit", "8 16 24", "............xx.x", tune="A2", lv=-24, rev=0.15, side=0.3),
            P("crash", "hit", "1 9 17 25", "x...............", lv=-33, rev=0.2),
            P("riser", "hit", "31-32", "x-------------------------------", lv=-33, rev=0.2),
        ],
    },
    # Gardiens : riff au triton, et le thème corrompu, dont la dernière note tombe à côté (sol bémol).
    "boss": {
        "bpm": 157.5, "bars": 40, "level": -16, "room": (2.0, 0.8), "pump": ("x...x...x...x...", "1-16 25-40"),
        "chords": """Cm:8 Db/C Cm Cm:8 Ab G7b9  Cm:8 Db/C Cm Cm:8 Ab G7b9  Cm:8 Ab:8 Fm:8 Gsus4 G
                     Cm Db Dm7b5 Eb C/E Fm F#dim7 G7  Cm:8 Db/C Cm Fm Db Ab G7b9""",
        "parts": [
            P("bass_hot", "mel", "1-16", RIFF + RIFF_REPLY + RIFF + RIFF_TURN, lv=-18.5, rev=0.03, gate=0.85),
            P("bass_hot", "bass", "17-24", "0---------..0.0.", lv=-20, rev=0.05),
            P("bass_hot", "bass", "25-32", "0000000000000000", lv=-19, rev=0.02, duck=0.4, gate=0.7, accents="9577"),
            P("bass_hot", "mel", "33-40", RIFF + RIFF_REPLY + RIFF_CLIMB + RIFF_TURN, lv=-18.5, rev=0.03, gate=0.85),
            P("stab", "comp", "1-16 33-40", "x.......x..x....", lv=-24, rev=0.25, low=51, high=72),
            P("brass", "mel", "9-16", "C4:2 Eb4:2 | F4:3 Bb4:1 | Gb4:4 | F4:2 Eb4:2 | C4:2 Eb4:2 | F4:3 Bb4:1 | Ab4:4 | G4:2 B3:2",
              lv=-19, rev=0.3),
            P("lead_wide", "mel", "33-40", CORRUPT, up=12, lv=-19.5, rev=0.3),
            P("brass", "mel", "33-40", CORRUPT, lv=-22, rev=0.3),
            P("choir", "hold", "17-24", lv=-22, rev=0.45, low=55, high=74),
            P("strings", "mel", "17-24", "G4:4 | Eb5:3 D5:1 | C5:4 | Ab4:3 Bb4:1 | C5:4 | F5:3 Eb5:1 | D5:4 | B4:4", lv=-20, rev=0.4),
            P("choir", "hold", "33-40", lv=-24, rev=0.4, low=57, high=77, duck=0.3),
            P("lead_wide", "mel", "25-32", "C5:4 | Db5:4 | D5:4 | Eb5:4 | E5:4 | F5:4 | F#5:4 | G5:4", lv=-22, rev=0.3, duck=0.3),
            P("acid", "arp", "9-16", "0102030201020301", lv=-29, rev=0.2, echo=(3, 0.4, 0.4), side=0.35, duck=0.3),
            P("acid", "arp", "25-40", "0102030201020301",
              lv=-26.5, rev=0.2, echo=(3, 0.4, 0.4), side=0.35, duck=0.3, open=((24, 32, 40), (-1.5, 1.25, 0))),
            P("kick_hard", "hit", "1-16 33-40", "x..x..x.x.x...x.", lv=-19, rev=0.02),
            P("kick_hard", "hit", "17-24", "x.....x.........", lv=-19, rev=0.1),
            P("kick_hard", "hit", "25-32", "x...x...x...x...", lv=-19.5, rev=0.02),
            P("snare_hard", "hit", "1-16 33-40", "....x.......x...", lv=-21.5, rev=0.1),
            P("snare_big", "hit", "17-24", "........X.......", lv=-21, rev=0.35),
            P("snare_hard", "hit", "25-32", "x..............." * 2 + "x......." * 4 + "x..." * 8 + "x." * 8 + "x" * 8 + "X" * 8,
              lv=-24, rev=0.12),
            P("hat", "hit", "9-16 33-40", "x.xox.xox.xox.xo", lv=-38.5, side=0.2, lp=10000),
            P("tom", "hit", "4 8 12 16 36 40", "..........xx.x.x", tune="C3", lv=-24, rev=0.2, side=-0.25),
            P("tom", "hit", "18 20 22 24", "........x..x.xx.", tune="G2", lv=-23, rev=0.35, side=0.25),
            P("clank", "hit", "1-16", "............................x...", tune="F#4", lv=-29, rev=0.5, side=0.5),
            P("boom", "hit", "1 17 33", "x...............", lv=-23, rev=0.4),
            P("crash", "hit", "1 9 17 25 33", "x...............", lv=-33, rev=0.25),
            P("riser", "hit", "29-32", "x---------------------------------------------------------------", lv=-31, rev=0.2),
        ],
    },
    # Zénith : le thème en majeur aveuglant, dont la dernière note se brise d'un demi-ton. Au centre, Inès.
    "zenith": {
        "bpm": 161, "bars": 44, "level": -16, "room": (2.8, 1.1), "pump": ("x...x...x...x...", "1-24 33-44"),
        "chords": """C Ab Bb Gb Ab E G7sus4 G7  Cm:8 Ab Bb Cm:8 Fm G  Cm:8 Ab Bb Cm:8 Fm G
                     F C/E Dm7 Am7 F G C:8  C Ab Bb Gb Ab E F G Am F G7sus4 G7""",
        "parts": [
            P("wall", "hold", "1-8 33-44", lv=-22, rev=0.3, duck=0.45, hp=180),
            P("choir", "hold", "1-8 33-44", lv=-24, rev=0.45, low=60, high=79, duck=0.2),
            P("organ", "hold", "33-44", lv=-27, rev=0.35, low=60, high=79),
            P("bass_hot", "bass", "1-8 33-44", "0.0.0.0.0.0.0.80", lv=-19.5, rev=0.02, duck=0.45, gate=0.85),
            P("bass_hot", "bass", "9-24", "0080008000800380", lv=-19, rev=0.02, duck=0.35, gate=0.8, accents="9687"),
            P("sub", "bass", "25-32", "0---------------", lv=-25, rev=0),
            P("lead_wide", "mel", "1-8", BROKEN + "D5:1 F5:1 G5:1 C6:1 | B5:4",
              lv=-18.5, rev=0.3, echo=(3, 0.35, 0.2)),
            P("stab", "comp", "9-24", "x..x..x..x..x...", lv=-25, rev=0.2, gate=0.9, duck=0.2, low=51, high=72),
            P("lead_hot", "mel", "17-24", """
                C5:.5 Eb5:.5 F5:.5 Bb5:1 G5:1.5 | -:.5 F5:.5 Eb5:.5 C5:.5 D5:1 Eb5:1 | C5:.5 Eb5:.5 F5:.5 Bb5:1 Ab5:1.5 | F5:1 D5:1 Bb4:2 |
                C5:.5 Eb5:.5 F5:.5 Bb5:1 G5:1.5 | -:.5 G5:.5 Bb5:.5 C6:1.5 Bb5:1 | Ab5:1.5 G5:.5 F5:1 C5:1 | D5:1 G5:1 B5:2""",
              lv=-19, rev=0.2, echo=(3, 0.4, 0.3)),
            P("brass", "mel", "9-16", """C4:1.5 G3:.5 C4:1 Eb4:1 | D4:1.5 Eb4:.5 C4:2 | Ab3:1.5 Eb4:.5 C4:2 | Bb3:1.5 F4:.5 D4:2 |
                C4:1.5 G3:.5 C4:1 Eb4:1 | F4:1.5 G4:.5 Eb4:2 | F4:1.5 Ab4:.5 C5:2 | B4:1.5 G4:.5 D4:2""", lv=-20, rev=0.25),
            P("pad_warm", "hold", "25-32", lv=-24, rev=0.5, low=55, high=76),
            P("choir_oo", "hold", "25-32", lv=-24, rev=0.6, low=60, high=79),
            P("box", "mel", "25-32", """A4:1 C5:1 D5:1.5 G5:.5 | E5:4 | A4:1 C5:1 D5:1.5 G5:.5 | A5:2.5 G5:.5 E5:1 |
                C6:1.5 B5:.5 A5:1 G5:1 | D5:4 | E5:4 | -:4""", lv=-19.5, rev=0.5, up=12, echo=(6, 0.4, 0.4)),
            P("lead_wide", "mel", "33-44", ZENITH_END, lv=-18, rev=0.3, echo=(3, 0.35, 0.2)),
            P("glock", "mel", "33-44", ZENITH_END, lv=-26, rev=0.4, up=12),
            P("acid", "arp", "1-24", "0123456543210246",
              lv=-27, rev=0.2, echo=(3, 0.4, 0.4), side=0.3, duck=0.3, open=((0, 8, 9, 24), (0.75, 0.75, -1, 1))),
            P("gold", "arp", "33-44", "0246135724613572", lv=-26.5, rev=0.25, echo=(3, 0.4, 0.4), side=-0.3, up=12),
            P("kick_hard", "hit", "1-8 33-44", "x...x...x...x...", lv=-19.5, rev=0.02),
            P("kick_hard", "hit", "9-24", "x..x..x..x..x...", lv=-19.5, rev=0.02),
            P("heart", "hit", "25-30", "x...x...........", lv=-23, rev=0.2),
            P("snare_hard", "hit", "1-24 33-44", "....x.......x..o", lv=-21.5, rev=0.12),
            P("snare_hard", "hit", "31-32", "x...x...x...x...x.x.x.x.xxxxXXXX", lv=-23, rev=0.15),
            P("hat", "hit", "1-24 33-44", "x.xox.xox.xox.xo", lv=-38.5, side=0.2, lp=10000),
            P("tom", "hit", "8 16 24 38 44", "........x.xx.xxx", tune="C3", lv=-23.5, rev=0.2),
            P("crash", "hit", "1 9 17 33 39", "x...............", lv=-32.5, rev=0.3),
            P("boom", "hit", "25 33", "x...............", lv=-23, rev=0.5),
            P("riser", "hit", "31-32", "x-------------------------------", lv=-30, rev=0.3),
        ],
    },
    # Le jour : le thème entier, qui trouve enfin sa tonique. Là où le souvenir passait en mineur, tout reste clair.
    "finale": {
        "bpm": 84, "bars": 24, "room": (3.4, 1.1), "pump": ("x.......x.......", "13-20"),
        "chords": """Fmaj9 C/E Dm9 G7sus4  Fmaj7 C/E Dm9 Am7 Fmaj7 C/E Dm7:2 G7sus4:2 C
                     Fmaj7 C/E Dm9 Am7 Fmaj7 C/G Dm7:2 G7:2 C  Fmaj9 G6 Cadd9:8""",
        "parts": [
            P("pad_warm", "hold", "1-24", lv=-24, rev=0.4, hp=120, low=52, high=74, duck=0.2),
            P("strings", "hold", "1-24",
              lv=-25, rev=0.45, hp=180, duck=0.2, low=57, high=79, open=((0, 4, 12, 20, 24), (-1.25, 0, 0.75, 0.75, -1.25))),
            P("choir", "hold", "13-22", lv=-25, rev=0.55, low=60, high=81, duck=0.15),
            P("sub", "bass", "1-8 21-24", "0---------------", lv=-25, rev=0),
            P("bass_round", "bass", "9-12", "0-----5-8-----5-", lv=-22.5, rev=0.05),
            P("bass", "bass", "13-20", "0.0.0.000.0.0.80", lv=-21, rev=0.03, duck=0.35),
            P("glock", "arp", "1-4 21-24", "0.2.4.6.5.3.1.3.", lv=-29, rev=0.5, echo=(3, 0.5, 0.7), up=12, side=0.25, accents="8464"),
            P("piano", "arp", "5-12", "0.1.2.3.1.2.3.4.", lv=-26, rev=0.3, low=52, high=72, loose=0.012, accents="8465", side=-0.15),
            P("pluck", "arp", "13-20", "0123423401234234", lv=-28, rev=0.3, echo=(3, 0.45, 0.6), up=12, side=0.3, duck=0.3, lp=7000),
            P("piano", "mel", "5-12", THEME, lv=-19.5, rev=0.35, loose=0.012),
            P("lead_wide", "mel", "13-20", THEME, lv=-19, rev=0.4, echo=(6, 0.35, 0.25), up=12, lp=9000),
            P("lead", "mel", "13-20", "A4:2 C5:2 | G4:4 | F4:2 A4:2 | G4:2 E4:2 | A4:2 C5:2 | E5:2 D5:2 | C5:2 B4:2 | C5:4",
              lv=-24, rev=0.35, side=-0.2),
            P("bell", "mel", "21-24", "A5:1 C6:1 D6:1.5 G6:.5 | E6:4 | -:2 D6:1 E6:1 | C6:4", lv=-23.5, rev=0.6, echo=(6, 0.5, 0.5)),
            P("kick_soft", "hit", "9-12", "x.......x.......", lv=-24, rev=0.04),
            P("kick", "hit", "13-20", "x.....x.x.......", lv=-20.5, rev=0.04),
            P("snare_big", "hit", "13-20", "....x.......x...", lv=-23, rev=0.25),
            P("shaker", "hit", "9-20", "o.x.o.x.o.x.o.xo", lv=-39.5, side=-0.25, lp=9000),
            P("hat", "hit", "13-20", "x.x.x.x.x.x.x.x.", lv=-40.5, side=0.25, lp=10000),
            P("tom", "hit", "12", "........x..x.xxx", tune="G2", lv=-25, rev=0.3),
            P("tom", "hit", "16", "..........x.x.xx", tune="C3", lv=-26, rev=0.3),
            P("riser", "hit", "12", "x---------------", lv=-33, rev=0.3),
            P("crash", "hit", "13 17 21", "x...............", lv=-34, rev=0.35),
        ],
    },
}


# --- Bruitages : outils --------------------------------------------------------------

def mono(x):
    """Moyenne des canaux."""
    return x.mean(0) if x.ndim == 2 else x


def one_shot(seconds, *parts, space=0.0, rt=0.8):
    """Superpose (instant, gain, son) en mono, avec un peu de réverbération et une fin propre."""
    n = int(seconds * SR)
    out = np.zeros(n + int(rt * SR))
    for at, gain, sound in parts:
        start = int(at * SR)
        sound = mono(sound)[: n - start]
        out[start : start + len(sound)] += gain * sound
    if space:
        out += space * mono(reverb(np.stack([out, out]), rt))
    fade = min(n // 6, int(0.12 * SR))
    out[n - fade : n] *= np.linspace(1, 0, fade) ** 1.5
    return out[:n]


def osc(wave, f, q=0.7, cut=15000):
    """Oscillateur dont la fréquence suit f (tableau, en Hz)."""
    return read(periods(wave, float(np.exp(np.log(f).mean())), (cut,), q), np.cumsum(f) / SR, None)


def ramp(seconds, start, end, bend=1.0):
    """Glissement exponentiel de start à end ; bend < 1 file au début, > 1 à la fin."""
    t = times(seconds)
    return start * (end / start) ** ((t / t[-1]) ** bend)


def pulse(t, attack, ring):
    """Attaque linéaire puis déclin."""
    return np.minimum(t / attack, 1) * fall(t, ring)


def swell(seconds, peak=0.6, power=2.0):
    """Souffle : monte jusqu'à `peak` (part de la durée) puis redescend."""
    x = np.linspace(0, 1, int(seconds * SR))
    return np.where(x < peak, x / peak, (1 - x) / (1 - peak)) ** power


def breath(seconds, centre, octaves=0.7, seed=0):
    """Bruit dont la bande se déplace : centre est un tableau de fréquences ou un nombre."""
    t = times(seconds)
    centre = np.broadcast_to(centre, len(t))
    return sweep(hiss(len(t), hp(60), seed=seed), lambda f, at: band(np.interp(at, t, centre), octaves)(f))


def note(inst, name, seconds=0.2, vel=0.9):
    """Une note d'un instrument des musiques, pour un bruitage."""
    return sound(inst, midi(name), seconds, vel)


def tune(inst, text, step, seconds=0.2, start=0.0, gain=1.0):
    """Suite de notes régulières « A5 C6 - G6 » pour bruitages et jingles."""
    return [(start + i * step, gain, note(inst, name, seconds)) for i, name in enumerate(text.split()) if name != "-"]


def chord(inst, text, seconds, start=0.0, gain=0.4, strum=0.0):
    """Accord, égrené si `strum` > 0."""
    return tune(inst, text, strum, seconds, start, gain)


def shards(seconds, count, seed, low=1700, high=5200):
    """Éclats de verre : petites lames accordées au hasard, serrées au début puis rares."""
    dice, out = rng("shards", seed), np.zeros(int((seconds + 0.6) * SR))
    for _ in range(count):
        ping = modal(dice.uniform(low, high), [(1, 1, dice.uniform(0.02, 0.07)), (2.32, 0.4, 0.02), (3.9, 0.2, 0.012)], attack=0.0005)
        add(out, ping[: int(0.5 * SR)], int(seconds * dice.random() ** 1.8 * SR), dice.uniform(0.15, 0.5))
    return out[: int(seconds * SR)]


def crush(x, hold, levels=12):
    """Numérique abîmé : échantillons bloqués et quantifiés."""
    return np.round(np.repeat(x[::hold], hold)[: len(x)] * levels) / levels


def tone(n, f, *harmonics):
    """Son tenu qui boucle : la fréquence est arrondie à un nombre entier de périodes sur n échantillons."""
    base = round(f * n / SR) / n
    return sum(g * np.sin(TAU * base * k * np.arange(n) + k) for k, g in harmonics)


# --- Bruitages : combat ----------------------------------------------------------------

def laser(seconds, top, floor, drop, ring, width=1.0):
    """Tir : une dent de scie qui plonge, modulée par elle-même, et un claquement d'air."""
    t = times(seconds)
    f = floor + (top - floor) * (0.65 * np.exp(-t / drop) + 0.35 * np.exp(-t / (3 * drop)))
    phase = TAU * np.cumsum(f) / SR
    beam = np.sin(phase + 1.4 * np.sin(2 * phase + 0.5) * np.exp(-t / ring)) + 0.5 * np.sin(phase * 1.503)
    return np.tanh(1.8 * width * beam * pulse(t, 0.0008, ring))


def laser_big():
    """Rayon épais : quatre dents de scie saturées, un grésillement et un coup sourd."""
    t = times(0.75)
    body = np.minimum(t / 0.004, 1) * np.exp(-np.maximum(t - 0.25, 0) / 0.11)
    f = 62 + 700 * np.exp(-t / 0.045)
    beam = sum(osc("saw", f * k, cut=3800, q=1.5) for k in (1, 1.007, 1.498, 2.011))
    sizzle = breath(0.75, ramp(0.75, 5200, 900), 1.1, "sizzle") * (0.6 + 0.4 * np.sin(TAU * 57 * t))
    return one_shot(0.75, (0, 0.8, np.tanh(1.3 * beam * body)), (0, 0.5, sizzle * body), (0, 1.0, thump(48, 5, 0.03, 0.16, 2)),
                    (0, 0.6, laser(0.3, 5200, 300, 0.03, 0.08)), space=0.12)


def emp():
    """Onde électromagnétique : un battement qui ralentit, traversé d'arcs."""
    t = times(0.95)
    wobble = 0.5 + 0.5 * np.cos(TAU * np.cumsum(ramp(0.95, 34, 7)) / SR)
    wave = osc("saw", 92 + 60 * np.exp(-t / 0.2), cut=9000)
    centre = 260 * 2 ** (3.6 * np.sin(np.pi * np.minimum(t / 0.8, 1)) ** 2)
    swept = sweep(wave, lambda f, at: band(np.interp(at, t, centre), 0.55)(f) + 0.06)
    dice, arcs = rng("emp"), np.zeros(len(t))
    for _ in range(26):
        add(arcs, laser(0.03, dice.uniform(3000, 7000), 900, 0.004, 0.008), int(dice.random() ** 1.5 * 0.8 * SR), dice.uniform(0.1, 0.5))
    return one_shot(0.95, (0, 2.2, swept * wobble * pulse(t, 0.005, 0.4)), (0, 0.9, thump(40, 4, 0.05, 0.22, 1.8)), (0, 0.35, arcs),
                    (0, 0.25, np.sin(TAU * np.cumsum(ramp(0.95, 2600, 180)) / SR) * pulse(t, 0.002, 0.12)), space=0.2)


def charge():
    """Accumulation : le sifflement monte de trois octaves en tremblant de plus en plus vite."""
    t = times(0.8)
    rise = (t / 0.8) ** 1.6
    whine = osc("saw", ramp(0.8, 95, 760, 1.3), cut=4200, q=1.4) * (0.65 + 0.35 * np.sin(TAU * np.cumsum(ramp(0.8, 9, 34)) / SR))
    return one_shot(0.82, (0, 0.6, whine * rise), (0, 0.35, breath(0.8, ramp(0.8, 500, 5200), 0.6, "charge") * rise),
                    (0, 0.35, np.sin(TAU * np.cumsum(ramp(0.8, 190, 1520, 1.3)) / SR) * rise))


def growl(seconds, f, seed):
    """Rugissement de machine : moteur rauque, ferraille et mâchoire qui s'ouvre."""
    t = times(seconds)
    rough = 1 + 0.12 * hiss(len(t), lp(38), seed=seed)
    motor = sum(osc("saw", f * rough * k, cut=5000) for k in (1, 1.013, 0.502, 1.49))
    jaw = 320 * 2 ** (1.7 * np.sin(np.pi * t / seconds) ** 1.5)
    voice = sweep(motor, lambda f, at: band(np.interp(at, t, jaw), 0.6)(f) + 0.35 * lp(160)(f))
    return np.tanh(1.6 * voice) * swell(seconds, 0.22, 0.7)


def enemy_die():
    """Machine qui lâche : la tension s'effondre en hoquetant."""
    t = times(0.85)
    stutter = np.where(t < 0.3, 1, (np.sin(TAU * np.cumsum(ramp(0.85, 26, 9)) / SR) > -0.2) * 1.0)
    return one_shot(0.85, (0, 0.7, osc("saw", ramp(0.85, 620, 38, 0.8), cut=3200) * pulse(t, 0.002, 0.45) * stutter),
                    (0, 0.4, crush(breath(0.5, ramp(0.5, 3800, 260), 0.8, "die"), 5) * pulse(times(0.5), 0.002, 0.16)),
                    (0, 0.8, thump(62, 2.5, 0.03, 0.12)), (0.52, 0.5, thump(44, 1.5, 0.03, 0.09)), space=0.2)


def virus():
    """Infection : un carré quantifié qui saute entre deux hauteurs."""
    t = times(0.45)
    f = ramp(0.45, 520, 150) * 2 ** (0.35 * np.sign(np.sin(TAU * 17 * t)))
    return one_shot(0.45, (0, 0.6, crush(osc("square", f, cut=2600), 11, 7) * pulse(t, 0.004, 0.2)),
                    (0, 0.3, breath(0.45, 900, 1.2, "virus") * pulse(t, 0.01, 0.14) * (np.sin(TAU * 34 * t) > 0)))


def stun():
    """Arc électrique instable."""
    t = times(0.42)
    arc = np.sin(TAU * np.cumsum(1500 + 900 * np.sign(np.sin(TAU * 25 * t)) + 300 * hiss(len(t), lp(60), seed="stun")) / SR)
    buzz = osc("saw", np.full(len(t), 100.0), cut=5000) * (hiss(len(t), lp(45), seed="arc") > 0.1)
    return one_shot(0.42, (0, 0.45, arc * pulse(t, 0.002, 0.18)),
                    (0, 0.5, buzz * pulse(t, 0.002, 0.2)))


def glitch():
    """Parasite : des tranches de carré, de bruit et de silence recollées trop vite."""
    slices = []
    for i, f in enumerate((1480, None, 370, 0, 3200, None, 740, 988, None, 185, 0, 2600)):
        t = times((0.011, 0.018, 0.024)[i % 3])
        x = hiss(len(t), hp(1200), lp(8000), seed=i) * 0.4 if f is None else np.sign(np.sin(TAU * f * t)) * 0.55 * (f > 0)
        slices.append(x * np.minimum(np.minimum(t, t[-1] - t) / 0.0006, 1))
    return one_shot(0.2, (0, 1, crush(shape(np.concatenate(slices), lp(7000)), 4)))


# --- Bruitages : monde et histoire --------------------------------------------------------

def thunder():
    """Deux craquements, puis un roulement."""
    t = times(2.8)
    rolling = 0.35 + 0.65 * np.clip(0.6 + 0.6 * hiss(len(t), lp(3.2), seed="roll"), 0, 1.6)
    return one_shot(2.8, (0, 0.5, burst(0.35, 0.06, hp(700), lp(6000, 1), seed="crack")),
                    (0.05, 0.35, burst(0.3, 0.07, hp(400), lp(3500), seed="crack2")),
                    (0.02, 1.0, hiss(len(t), hp(35), lp(150, 1), seed="rumble") * rolling * pulse(t, 0.04, 0.8)),
                    (0, 0.8, thump(38, 2, 0.1, 0.35)), space=0.35, rt=2.2)


def ignite():
    """Grand allumage : relais, tension qui monte d'une octave, thème d'Inès en éclats, accord majeur."""
    t = times(2.4)
    hum = sum(osc("saw", ramp(2.4, 55 * k, 110 * k, 0.6), cut=2600) for k in (1, 1.004, 1.5, 2.003))
    return one_shot(2.4, (0, 0.9, thump(70, 2, 0.02, 0.07)), (0.02, 0.3, plate(300, 0.12, "relais")),
                    (0.05, 0.3, hum * swell(2.4, 0.55, 1.6)),
                    (0.05, 0.2, breath(2.3, ramp(2.3, 260, 5200), 0.8, "ignite") * swell(2.3, 0.45, 2.2)),
                    *chord("strings", "C4 G4 C5 E5 G5", 1.0, 0.75, 0.22), *tune("glock", "A5 C6 D6 G6 E7", 0.09, start=1.05, gain=0.3),
                    (1.05, 0.5, thump(55, 1.5, 0.05, 0.25)), space=0.4, rt=1.8)


def crash():
    """Camion : deux chocs, tôle froissée, phares qui éclatent."""
    dice = rng("crash")
    metal = [(dice.uniform(0, 0.35), dice.uniform(0.25, 0.7), plate(dice.uniform(140, 620), dice.uniform(0.08, 0.3), i)) for i in range(9)]
    crunch = [(at, gain, burst(0.16, 0.035, hp(250), lp(5200), seed=("tole", at)))
              for at, gain in ((0, 0.6), (0.05, 0.48), (0.11, 0.54), (0.2, 0.3), (0.31, 0.24))]
    return one_shot(1.8, (0, 1.3, thump(42, 3, 0.04, 0.2, 3)), (0.07, 0.8, thump(58, 2, 0.03, 0.12, 2)), *metal, *crunch,
                    (0.06, 0.9, shards(1.3, 38, "phare")), (0.05, 0.25, burst(0.9, 0.2, hp(2500), lp(9000), seed="verre")), space=0.3,
                    rt=1.4)


def meow():
    """Miaulement : source vocale dont les formants vont de « mi » à « a » puis « ou »."""
    t = times(0.56)
    f = np.interp(t, (0, 0.09, 0.22, 0.42, 0.56), (430, 590, 700, 560, 400)) * (1 + 0.012 * np.sin(TAU * 7 * t))
    source = osc("saw", f, cut=9000) + 0.06 * hiss(len(t), hp(1500), lp(7000), seed="chat")
    first = np.interp(t, (0, 0.08, 0.24, 0.40, 0.56), (330, 480, 980, 760, 420))
    second = np.interp(t, (0, 0.08, 0.24, 0.40, 0.56), (1900, 2500, 1900, 1300, 850))

    def mouth(fr, at):
        a, b = np.interp(at, t, first), np.interp(at, t, second)
        return 0.02 + sum(g * np.exp(-(((fr - f) / width) ** 2)) for f, g, width in ((a, 1, 190), (b, 0.55, 300), (3900, 0.1, 700)))

    return one_shot(0.56, (0, 1, sweep(source, mouth, 512) * np.interp(t, (0, 0.05, 0.2, 0.4, 0.56), (0, 0.6, 1, 0.7, 0))), space=0.08,
                    rt=0.3)


def hologram():
    """Apparition : un accord de lumière qui scintille avant de se fixer."""
    t = times(0.75)
    flicker = 0.55 + 0.45 * np.sign(np.sin(TAU * np.cumsum(ramp(0.75, 38, 11)) / SR)) * np.exp(-t / 0.25)
    rise = 1 - 0.5 * np.exp(-t / 0.05)
    glow = sum(g * np.sin(TAU * np.cumsum(f * rise) / SR) for f, g in ((440, 0.5), (659.3, 0.45), (987.8, 0.3), (1760, 0.16), (2637, 0.08)))
    return one_shot(0.75, (0, 0.6, glow * flicker * pulse(t, 0.03, 0.32)),
                    (0, 0.16, crush(breath(0.4, ramp(0.4, 1200, 6000), 0.7, "holo"), 3) * swell(0.4, 0.3)), space=0.25)


# --- Bruitages : ambiances en boucle ----------------------------------------------------------

def rain_loop(n):
    """Pluie, gouttes proches et gouttière."""
    near = drops(n, 30, 1500, 3800, "pluie").mean(0)
    gutter = drops(n, 7, 420, 900, "gouttière").mean(0)
    return hiss(n, hp(400), lp(3400, 1), seed="pluie") * slow(n, (1, 2, 3), 0.25) * 0.3 + near * 1.4 + gutter * 1.2


def waves_loop(n):
    """Houle : deux vagues par boucle, écume et clapotis contre le quai."""
    x = np.arange(n) / n
    wash = np.maximum(np.sin(np.pi * ((2 * x + 0.1 * np.sin(TAU * x)) % 1)) ** 2 * (0.75 + 0.25 * np.cos(TAU * x)), 0)
    lap = drops(n, 5, 260, 620, "clapotis").mean(0)
    swell_low = hiss(n, hp(40), lp(170, 1.5), seed="mer") * (0.45 + 0.4 * wash)
    foam = hiss(n, band(700, 1.5), lp(3000), seed="écume") * wash**1.5
    return swell_low + 0.7 * foam + 1.1 * shape(lap, lp(900))


def city_loop(n):
    """Rumeur, néon qui grésille, sirène lointaine à deux tons."""
    rumour = hiss(n, hp(35), lp(150, 1.4), seed="ville") * slow(n, (1, 3), 0.35)
    traffic = hiss(n, band(480, 1.1), seed="trafic") * slow(n, (1, 2), 0.8, 4)
    neon = shape(np.sign(tone(n, 100, (1, 1))), hp(1100), lp(5000)) * 0.05 * (hiss(n, lp(9), seed="néon") > -0.7)
    t = np.arange(n) / SR
    passing = np.clip(np.sin(np.pi * (t - 0.8) / 5.6), 0, 1) ** 2 * (t < 6.4)
    siren = shape(np.sin(TAU * np.cumsum(np.where((t / 0.62).astype(int) % 2, 580, 435)) / SR), lp(1200)) * passing
    return rumour + 0.35 * traffic + neon + mono(reverb(np.stack([siren, siren]), 2.8)) * 0.055


def metro_loop(n):
    """Souffle du tunnel, gouttes, rame fantôme."""
    air = hiss(n, band(150, 0.9), seed="tunnel") * slow(n, (1, 2, 3), 0.55)
    draught = hiss(n, band(520, 0.6), seed="souffle") * slow(n, (2, 3), 0.8, 2)
    far = np.zeros(n)
    for at, gain, f0 in ((0.9, 1, 1150), (3.4, 0.6, 1480), (3.75, 0.35, 1480), (6.1, 0.8, 980)):
        add(far, mono(drip(f0)), int(at * SR), gain)
    add(far, mono(sound("train", 60, 5.5, 1.0)), int(3.9 * SR), 0.28)
    hum = tone(n, 50, (1, 1), (2, 0.8), (3, 0.3))
    return air + 0.22 * draught + 0.05 * hum + 0.25 * far + 0.9 * mono(reverb(np.stack([far, far]), 3.2, 0.8))


def hospital_loop(n):
    """Ventilation, ballast des tubes, moniteur au bout du couloir."""
    vent = hiss(n, hp(70), lp(420, 1.5), seed="ventilation") * slow(n, (1, 2), 0.18) + hiss(n, band(1250, 0.35), seed="grille") * 0.10
    ballast = tone(n, 100, (1, 0.5), (2, 1), (4, 0.35), (6, 0.2)) * 0.07
    far = np.zeros(n)
    for at in (0.5, 2.5, 4.5, 5.1, 6.9):
        add(far, mono(note("beep", "B5", 0.12, 0.8)), int(at * SR), 0.5)
    return vent + ballast + mono(reverb(np.stack([far, far]), 2.6)) * 0.55


def server_loop(n):
    """Ventilateurs qui battent entre eux, ronflement, disque qui gratte."""
    fans = hiss(n, band(260, 1.6), seed="fans") * 0.8 + hiss(n, band(1400, 1.1), seed="air") * 0.35
    whine = sum(tone(n, f, (1, 1), (2, 0.4), (5, 0.12)) * slow(n, (k,), 0.5, k) for k, f in ((1, 117), (2, 118.5), (3, 176))) * 0.09
    dice, disk = rng("disque"), np.zeros(n)
    for at in (1.1, 1.17, 1.21, 1.36, 3.9, 3.96, 4.1, 4.13, 4.19, 5.2):
        add(disk, burst(0.02, 0.003, hp(1500), lp(6000), seed=at).mean(0), int(at * SR), dice.uniform(0.2, 0.6))
    return fans + whine + tone(n, 49, (1, 0.7), (2, 1), (3, 0.35)) * 0.32 + disk * 0.5


def wind_loop(n):
    """Rafales d'altitude : deux sifflements dont la hauteur dérive."""
    x = np.arange(n) / n
    out = hiss(n, hp(40), lp(200, 1.5), seed="rafale") * slow(n, (1, 2, 3), 0.6)
    for side, (centre, width, gain) in enumerate(((430, 0.35, 0.9), (820, 0.22, 0.4))):
        path = centre * 2 ** (0.5 * np.sin(TAU * (x + side * 0.4)) + 0.22 * np.sin(TAU * (3 * x + side)))
        whistle = sweep(hiss(n, hp(60), lp(4000), seed=side), lambda f, at: band(np.interp(at, x * n / SR, path), width)(f), 2048)
        out = out + whistle * slow(n, (1, 2, 3), 0.7, side + 7) * gain * 4
    return out


# --- Bruitages : interface et jingles -----------------------------------------------------------

def blip(seconds, start, end=None, ring=0.03, edge=0.003, colour=0.12):
    """Petite note électronique ronde."""
    t = times(seconds)
    phase = TAU * np.cumsum(ramp(seconds, start, end or start)) / SR
    return (np.sin(phase) + colour * np.sin(2 * phase) + 0.4 * colour * np.sin(5 * phase)) * pulse(t, edge, ring)


def brake(x, low=0.3):
    """Bande qu'on arrête à la main : la lecture ralentit jusqu'à `low`."""
    speed = np.linspace(1, 0, x.shape[-1]) ** 0.8 * (1 - low) + low
    return np.interp(np.cumsum(speed), np.arange(x.shape[-1]), mono(x))


def item_get():
    """Objet obtenu : quatre notes dorées, puis un accord clair."""
    return one_shot(1.4, *tune("gold", "G4 C5 D5 G5", 0.08, gain=0.7), *chord("keys", "C5 E5 G5 D6", 0.8, 0.33, 0.3, 0.012),
                    *tune("glock", "E6 G6", 0.09, start=0.33, gain=0.3), (0.33, 0.35, note("sub", "C3", 0.6)), space=0.3, rt=1.3)


def level_up():
    """Niveau gagné : trois arpèges qui montent vers un do majeur."""
    return one_shot(2.0, *tune("gold", "F4 A4 C5 E5 G4 B4 D5 G5 C5 E5 G5 C6", 0.06, gain=0.6),
                    *chord("stab", "C5 E5 G5 C6", 0.25, 0.74, 0.3), *chord("strings", "C4 G4 C5 E5", 0.75, 0.7, 0.25),
                    *tune("glock", "E6 G6 C7", 0.08, start=0.76, gain=0.3), (0.74, 0.5, note("sub", "C3", 0.8)),
                    (0.74, 0.12, note("crash", "C4")), space=0.3, rt=1.4)


def victory():
    """Le thème d'Inès en fanfare : quatre notes lancées, la cinquième tenue en majeur."""
    beat = 0.17
    return one_shot(2.5, *tune("lead_hot", "A4 C5 D5 G5", beat, 0.13, gain=0.55), *tune("glock", "A5 C6 D6 G6", beat, gain=0.22),
                    (4 * beat, 0.6, note("lead_hot", "E5", 1.1)), (4 * beat, 0.3, note("glock", "E6")),
                    *chord("stab", "F4 A4 C5", 0.2, 0, 0.25), *chord("stab", "G4 B4 D5", 0.2, 2 * beat, 0.25),
                    *chord("wall", "C4 G4 C5 E5", 1.1, 4 * beat, 0.22), (0, 0.5, note("bass", "F2", 0.3)),
                    (2 * beat, 0.5, note("bass", "G2", 0.3)), (4 * beat, 0.6, note("bass", "C2", 1.0)), (0, 0.7, note("kick", "C4")),
                    (2 * beat, 0.7, note("kick", "C4")), (3 * beat, 0.5, note("snare", "C4")), (4 * beat, 0.9, note("kick", "C4")),
                    (4 * beat, 0.2, note("crash", "C4")), space=0.28, rt=1.6)


def defeat():
    """Le thème à l'envers, sur une bande qui s'arrête."""
    fallen = one_shot(2.6, *tune("lead", "E5 G5 D5 C5", 0.24, 0.2, gain=0.6), (0.96, 0.7, note("lead", "A4", 1.3)),
                      *chord("pad", "A3 C4 E4 B4", 1.7, 0.0, 0.3), (0, 0.4, note("sub", "A2", 1.9)), space=0.35, rt=1.8)
    return one_shot(2.5, (0, 1, brake(fallen, 0.45)), (0, 0.8, thump(45, 2, 0.05, 0.3)))


def ui_error():
    """Refus : deux dents de scie qui se frottent, deux fois."""
    t = times(0.06)
    rub = sum(osc("saw", np.full(len(t), f), cut=900) for f in (156.0, 165.0)) * swell(0.06, 0.15, 0.7)
    return one_shot(0.145, (0, 1, rub), (0.078, 1, rub))


def flatline():
    """Tracé plat : le si du moniteur, tenu, qui s'éteint."""
    t = times(2.5)
    beep = np.sin(TAU * hz(83) * t) + 0.12 * np.sin(3 * TAU * hz(83) * t)
    return one_shot(2.5, (0, 1, beep * np.minimum(t / 0.01, 1) * np.clip((2.5 - t) / 1.3, 0, 1) ** 1.6), space=0.2, rt=1.2)


def encounter():
    """Alerte qui grimpe, puis choc et bris à 0,46 s : l'instant où l'écran éclate (Screen.shatter)."""
    alarm = [(i * 0.055, 0.4 + 0.05 * i, blip(0.05, f, ring=0.02, colour=0.4))
             for i, f in enumerate((660, 622, 880, 831, 1175, 1109, 1568, 1480))]
    rise = breath(0.46, ramp(0.46, 300, 5200), 0.7, "alerte") * np.linspace(0, 1, int(0.46 * SR)) ** 2
    return one_shot(1.25, *alarm, (0, 0.4, rise), *chord("stab", "E3 Bb3 F4", 0.2, 0.46, 0.35), (0.46, 1.1, thump(46, 3, 0.03, 0.14, 2)),
                    (0.46, 0.35, burst(0.3, 0.06, hp(800), lp(9000), seed="bris")), (0.47, 0.55, shards(0.7, 24, "écran")), space=0.2)


def phone():
    """Notification VITE : le vibreur sur la table et deux notes, répétées plus bas."""
    buzz = osc("saw", np.full(int(0.07 * SR), 158.0), cut=700) * swell(0.07, 0.2, 0.5)
    return one_shot(0.8, (0, 0.22, buzz), (0.1, 0.22, buzz), *tune("gold", "E6 B6", 0.1, start=0.02, gain=0.6),
                    *tune("gold", "E6 B6", 0.1, start=0.34, gain=0.3), space=0.15, rt=0.5)


def buff():
    """Renfort : un accord de scies qui monte d'une octave, deux lames en réponse."""
    lift = sum(osc("saw", ramp(0.42, f, f * 2, 0.7), cut=2600) for f in (110, 164.8, 220.7)) * swell(0.42, 0.7, 1.2)
    return one_shot(0.5, (0, 0.25, lift), (0.27, 0.4, note("glock", "A5")), (0.33, 0.4, note("glock", "E6")), space=0.2)


# Un id → niveau de crête visé (dB) et son. Le moteur atténue déjà texte, pas et menus (-4 à -12 dB).
SFX = {
    # Interface feutrée : le « oui » monte comme le saut du thème (ré sol), le « non » en est la chute (sol mi).
    "ui_move": (-9, lambda: one_shot(0.05, (0, 1, blip(0.05, 1240, 1160, 0.010)), (0, 0.1, burst(0.01, 0.002, hp(2500), lp(7000))))),
    "ui_confirm": (-7, lambda: one_shot(0.14, (0, 0.7, blip(0.08, hz(74), ring=0.022)), (0.045, 1, blip(0.095, hz(79), ring=0.032)))),
    "ui_cancel": (-8, lambda: one_shot(0.14, (0, 0.8, blip(0.08, hz(67), ring=0.022)), (0.045, 1, blip(0.095, hz(64), ring=0.03)))),
    "ui_open": (-8, lambda: one_shot(0.145, (0, 1, blip(0.145, 300, 660, 0.06, 0.02)),
                                     (0, 0.35, breath(0.145, ramp(0.145, 600, 3600), 0.8, "o") * swell(0.145, 0.55)))),
    "ui_close": (-9, lambda: one_shot(0.145, (0, 1, blip(0.145, 620, 270, 0.05, 0.01)),
                                      (0, 0.35, breath(0.145, ramp(0.145, 3200, 500), 0.8, "f") * swell(0.145, 0.3)))),
    "ui_error": (-8, ui_error),
    "text_blip": (-8, lambda: one_shot(0.036, (0, 1, blip(0.036, 470, 440, 0.012, 0.005, 0.06)))),
    "emote": (-9, lambda: one_shot(0.12, (0, 1, blip(0.12, 560, 1050, 0.035, 0.006)))),
    "coin": (-6, lambda: one_shot(0.34, (0, 0.8, blip(0.07, hz(83), ring=0.03)), (0.06, 1, blip(0.28, hz(88), ring=0.07, colour=0.2)),
                                  space=0.08, rt=0.4)),
    # Déplacement et décor.
    "step": (-5, lambda: one_shot(0.08, (0, 0.8, thump(88, 0.8, 0.008, 0.011, 1)),
                                  (0.004, 0.22, burst(0.05, 0.009, hp(900), lp(4200), seed="pas")),
                                  (0.026, 0.09, burst(0.04, 0.008, hp(1800), lp(6000), seed="flaque")))),
    "bump": (-5, lambda: one_shot(0.14, (0, 0.7, thump(110, 1.0, 0.012, 0.025, 2.5)),
                                  (0, 0.6, burst(0.08, 0.016, hp(200), lp(1300), seed="choc")))),
    "chest_open": (-4, lambda: one_shot(0.75, (0, 0.5, blip(0.05, 1320, ring=0.02)), (0.07, 0.5, blip(0.06, 1760, ring=0.025)),
                                        (0.15, 0.5, thump(120, 1, 0.01, 0.03)),
                                        (0.15, 0.3, burst(0.3, 0.07, hp(1800), lp(8000), seed="vérin")),
                                        (0.15, 0.14, osc("saw", ramp(0.25, 95, 170), cut=1500) * swell(0.25, 0.3, 0.6)),
                                        *chord("glock", "D6 G6 B6", 0.3, 0.26, 0.25, 0.05), space=0.25)),
    "door_open": (-4, lambda: one_shot(1.05, (0, 0.7, thump(95, 1.2, 0.01, 0.03)),
                                       (0, 0.3, burst(0.4, 0.09, hp(1500), lp(7500), seed="porte")),
                                       (0.05, 0.25, breath(0.85, ramp(0.85, 240, 520), 0.8, "rail") * swell(0.85, 0.3, 0.7)),
                                       (0.05, 0.12, osc("saw", ramp(0.85, 62, 88), cut=700) * swell(0.85, 0.25, 0.6)),
                                       (0.88, 0.6, thump(80, 1, 0.012, 0.035)), space=0.15)),
    "save": (-4, lambda: one_shot(2.0, *chord("keys", "F3 C4 E4 A4", 1.0, 0.0, 0.35, 0.03),
                                  *tune("glock", "A5 C6 E6 G6", 0.13, start=0.12, gain=0.3), *chord("strings", "F3 C4 A4", 1.0, 0.0, 0.16),
                                  (0, 0.4, note("sub", "F2", 1.2)), space=0.45, rt=1.8)),
    "shard": (-4, lambda: one_shot(1.9, *tune("glock", "A5 C6 D6 G6 E7", 0.085, gain=0.4), (0, 0.3, shards(1.1, 22, "prisme", 2400, 7000)),
                                   (0.34, 0.2, note("bell", "E6")), *chord("pad_glass", "A4 E5 G5", 0.6, 0.0, 0.2), space=0.5, rt=1.9)),
    "ignite": (-2.5, ignite),
    "thunder": (-2, thunder),
    "crash": (-1.5, crash),
    "phone": (-5, phone),
    "hologram": (-6, hologram),
    "heartbeat": (-3, lambda: one_shot(1.0, (0, 1, thump(62, 1.2, 0.03, 0.07, 4)), (0.29, 0.75, thump(54, 1.0, 0.03, 0.065, 4)),
                                       (0, 0.45, burst(0.14, 0.035, hp(110), lp(520), seed="c1", attack=0.006)),
                                       (0.29, 0.35, burst(0.14, 0.035, hp(110), lp(460), seed="c2", attack=0.006)), space=0.12, rt=0.6)),
    "flatline": (-13, flatline),
    "meow": (-9, meow),
    "glitch": (-6, glitch),
    # Combat.
    "encounter": (-2.5, encounter),
    "swing": (-8, lambda: one_shot(0.26, (0, 0.35, burst(0.02, 0.004, hp(1500), lp(7000), seed="cran")),
                                   (0.02, 0.6, osc("saw", ramp(0.2, 240, 1500), cut=3800) * swell(0.2, 0.85, 1.2)),
                                   (0.2, 0.4, burst(0.02, 0.004, hp(1800), lp(8000), seed="cran2")))),
    "laser": (-3, lambda: one_shot(0.3, (0, 0.8, laser(0.26, 4600, 190, 0.024, 0.06)),
                                   (0, 0.6, burst(0.06, 0.011, hp(1800), lp(11000), seed="tir")), (0, 0.5, thump(125, 2, 0.012, 0.03)),
                                   space=0.10, rt=0.4)),
    "laser_big": (-1.5, laser_big),
    "emp": (-2, emp),
    "charge": (-4, charge),
    "hit": (-2, lambda: one_shot(0.22, (0, 0.6, thump(150, 1.8, 0.012, 0.028, 2.5)),
                                 (0, 0.75, burst(0.14, 0.026, hp(350), lp(5200), seed="hit")), (0, 1.5, plate(640, 0.05, "hit")))),
    "hit_crit": (-1.5, lambda: one_shot(0.38, (0, 0.7, thump(92, 3.2, 0.018, 0.06, 3)),
                                        (0, 0.9, burst(0.25, 0.045, hp(300), lp(7000), seed="crit")), (0, 1.7, plate(520, 0.09, "crit")),
                                        (0.01, 0.8, shards(0.25, 9, "crit")), space=0.08, rt=0.4)),
    "perfect": (-4, lambda: one_shot(0.39, (0, 0.5, burst(0.03, 0.005, hp(2500), lp(11000), seed="éclat")),
                                     *tune("glock", "D6 G6 B6", 0.035, gain=0.5), (0, 0.35, blip(0.12, 900, 3100, 0.05)), space=0.15,
                                     rt=0.4)),
    "parry": (-2.5, lambda: one_shot(0.38, (0, 1.6, plate(1180, 0.09, "parade")),
                                     (0, 0.7, burst(0.06, 0.010, hp(2500), lp(11000), seed="parade")),
                                     (0, 0.5, laser(0.18, 700, 2700, 0.05, 0.05)), (0, 0.4, thump(170, 1, 0.01, 0.025)), space=0.12,
                                     rt=0.4)),
    "guard": (-4, lambda: one_shot(0.28, (0, 0.6, thump(130, 0.9, 0.015, 0.04, 2)),
                                   (0, 0.6, burst(0.12, 0.03, hp(250), lp(2200), seed="garde")), (0, 0.7, plate(330, 0.05, "garde")),
                                   (0, 0.45, tone(int(0.26 * SR), 220, (1, 1), (2, 0.5), (3.02, 0.3)) * pulse(times(0.26), 0.004, 0.06)))),
    "miss": (-8, lambda: one_shot(0.24, (0, 1, breath(0.24, ramp(0.24, 2600, 600), 0.7, "vide") * swell(0.24, 0.35)),
                                  (0.02, 0.15, laser(0.2, 1500, 300, 0.06, 0.05)))),
    "shatter": (-2, lambda: one_shot(0.8, (0, 0.6, burst(0.25, 0.04, hp(1200), lp(11000), seed="verre")),
                                     (0, 0.9, shards(0.75, 42, "bris")), (0, 0.8, thump(85, 2.5, 0.015, 0.06, 2)), space=0.15)),
    "heal": (-5, lambda: one_shot(0.85, *tune("glock", "G5 C6 D6 G6 C7", 0.065, gain=0.35),
                                  (0, 0.25, drops(int(0.7 * SR), 60, 2200, 5200, "nanites")),
                                  (0, 0.18, breath(0.7, ramp(0.7, 700, 4200), 0.7, "soin") * swell(0.7, 0.5)),
                                  *chord("pad_warm", "C4 G4 E5", 0.2, 0.0, 0.3), space=0.35, rt=1.0)),
    "buff": (-5, buff),
    "poison": (-5, virus),
    "stun": (-6, stun),
    "skill": (-6, lambda: one_shot(0.5, (0, 0.35, breath(0.3, ramp(0.3, 400, 5200), 0.8, "art") * np.linspace(0, 1, int(0.3 * SR)) ** 1.5),
                                   (0, 0.4, blip(0.3, 260, 1040, 0.2, 0.1)), *tune("gold", "D5 A5 D6", 0.03, start=0.24, gain=0.5),
                                   space=0.25)),
    "enemy_die": (-2.5, enemy_die),
    "flee": (-5, lambda: one_shot(0.45, *[(i * 0.085, 0.8, thump(95, 0.8, 0.01, 0.015)) for i in range(4)],
                                  *[(i * 0.085, 0.2, burst(0.05, 0.01, hp(800), lp(4000), seed=i)) for i in range(4)],
                                  (0.08, 0.6, breath(0.36, ramp(0.36, 500, 2600), 0.7, "fuite") * swell(0.36, 0.6)))),
    "boss_roar": (-1.5, lambda: one_shot(1.4, (0, 0.9, growl(1.2, ramp(1.2, 74, 48), "roar")), (0, 0.8, thump(42, 2, 0.05, 0.3)),
                                         (0.05, 0.25, laser(1.0, 340, 210, 0.3, 0.35) * swell(1.0, 0.3, 0.8)), space=0.3, rt=1.6)),
    "item_get": (-3.5, item_get),
    "level_up": (-3, level_up),
    "victory": (-2.5, victory),
    "defeat": (-3.5, defeat),
}

# Un id → durée (s), niveau RMS visé (dB) et texture ; le moteur les joue 8 dB plus bas.
LOOPS = {
    "rain_loop": (6, -22.5, rain_loop),
    "waves_loop": (8, -21, waves_loop),
    "city_loop": (8, -22, city_loop),
    "metro_loop": (8, -22, metro_loop),
    "hospital_loop": (8, -24, hospital_loop),
    "server_loop": (6, -23, server_loop),
    "wind_loop": (8, -21, wind_loop),
}


# --- Sortie -----------------------------------------------------------------------

def write_music(name):
    """Mixe un morceau et l'encode en Ogg Vorbis."""
    path = os.path.join(ROOT, "music", name + ".ogg")
    mix = render(TRACKS[name]).T
    with sf.SoundFile(path, "w", SR, 2, format="OGG", subtype="VORBIS", compression_level=0.8) as out:
        for start in range(0, len(mix), SR):  # libsndfile déborde sa pile si on lui donne tout d'un coup
            out.write(mix[start : start + SR])
    return f"music {name}"


def resample(x, rate):
    """Change la fréquence d'échantillonnage par troncature du spectre (circulaire, donc sans couture)."""
    n = round(len(x) * rate / SR)
    return np.fft.irfft(np.fft.rfft(x)[: n // 2 + 1], n) * n / len(x)


def write_sfx(name):
    """Calcule un bruitage, l'amène au niveau voulu et l'écrit en WAV."""
    if name in LOOPS:
        seconds, level, build = LOOPS[name]
        rate = 22050
        x = resample(shape(build(int(seconds * SR)), hp(32), lp(9000, 6)), rate)
        x *= db(level) / np.sqrt((x**2).mean())
    else:
        level, build = SFX[name]
        rate, quiet = 32000, int(0.1 * SR)  # un silence encadre le son : le filtrage circulaire n'y ramène rien
        x = np.pad(build(), quiet)
        size = len(x) - 2 * quiet
        x = shape(x, hp(32, 1), lp(13500, 6))[quiet : quiet + size]
        x = resample(np.pad(x, (0, -size % 441)), rate)[: int(size * rate / SR)]
        x[-64:] *= np.linspace(1, 0, 64)
        x *= db(level) / np.abs(x).max()
    sf.write(os.path.join(ROOT, "sfx", name + ".wav"), x, rate, subtype="PCM_16")
    return f"sfx {name}"


def main(only):
    """Écrit les ids demandés, ou tous."""
    unknown = set(only) - set(TRACKS) - set(SFX) - set(LOOPS)
    if unknown:
        sys.exit("ids inconnus : " + " ".join(sorted(unknown)))
    for folder in ("music", "sfx"):
        os.makedirs(os.path.join(ROOT, folder), exist_ok=True)
    with ProcessPoolExecutor() as pool:
        jobs = [pool.submit(write_music if name in TRACKS else write_sfx, name) for name in only or [*TRACKS, *SFX, *LOOPS]]
        for job in jobs:
            print(job.result(), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
