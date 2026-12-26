#!/usr/bin/env python3
"""Synthesise assets/audio/shield_clang.wav: a short bright metallic parry."""
import math, random, struct, wave
RATE = 44100
random.seed(4)
PARTIALS = [(523, .5, 7), (1187, 1., 9), (1831, .8, 11), (2743, .75, 15), (3989, .5, 21), (5477, .35, 30), (7321, .2, 42)]
samples = []
for i in range(int(RATE * .62)):
    t = i / RATE
    v = sum(a * math.exp(-d * t) * math.sin(2 * math.pi * f * t * (1 + .0006 * math.sin(40 * t)) + f) for f, a, d in PARTIALS)
    v += random.uniform(-1, 1) * 2.4 * math.exp(-t * 170)           # steel on steel
    v += 1.3 * math.sin(2 * math.pi * 128 * t) * math.exp(-t * 30)  # weight of the arm
    samples.append(v * min(1, t * 2500) * min(1, (.62 - t) * 20))
peak = max(map(abs, samples))
with wave.open("assets/audio/shield_clang.wav", "wb") as out:
    out.setnchannels(1); out.setsampwidth(2); out.setframerate(RATE)
    out.writeframes(b"".join(struct.pack("<h", int(s / peak * 29000)) for s in samples))
