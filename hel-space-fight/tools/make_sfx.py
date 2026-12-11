"""Generates the short procedural sound effects used by the game (stdlib only).

Run:  python3 tools/make_sfx.py
Output goes to ../assets/. Replace any of the .wav files with your own if you like.
"""
import math
import os
import random
import struct
import wave

RATE = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
rng = random.Random(1234)


def write(name, samples, gain=0.6):
    peak = max(1e-9, max(abs(s) for s in samples))
    data = b"".join(struct.pack("<h", int(max(-1, min(1, s / peak * gain)) * 32767)) for s in samples)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)


def env(i, n, attack=0.01, power=2.0):
    t = i / n
    a = min(1.0, t / attack) if attack > 0 else 1.0
    return a * (1 - t) ** power


def sweep(f0, f1, dur, shape="sine", power=2.0):
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        f = f0 + (f1 - f0) * (i / n)
        phase += 2 * math.pi * f / RATE
        v = math.sin(phase)
        if shape == "square":
            v = 1.0 if v >= 0 else -1.0
            v = v * 0.6 + math.sin(phase) * 0.4
        out.append(v * env(i, n, 0.005, power))
    return out


def noise(dur, power=2.0, lowpass=0.0):
    n = int(RATE * dur)
    out, last = [], 0.0
    for i in range(n):
        v = rng.uniform(-1, 1)
        last = last * lowpass + v * (1 - lowpass)
        out.append(last * env(i, n, 0.002, power))
    return out


def mix(*tracks):
    n = max(len(t) for t in tracks)
    return [sum(t[i] if i < len(t) else 0.0 for t in tracks) for i in range(n)]


def seq(*tracks):
    out = []
    for t in tracks:
        out.extend(t)
    return out


# Player laser: short falling chirp
write("laser.wav", sweep(1500, 420, 0.13, "square", 1.6), 0.45)
# Enemy shot: lower blip
write("enemy_shot.wav", sweep(520, 240, 0.12, "square", 1.4), 0.35)
# Hit on player: crunchy noise + low thump
write("hit.wav", mix(noise(0.22, 1.8, 0.55), sweep(180, 60, 0.22, "sine", 1.5)), 0.7)
# Power-up pickup: rising arpeggio
write("pickup.wav", seq(*[sweep(f, f, 0.07, "sine", 0.8) for f in (523, 659, 784, 1047)]), 0.55)
# Shield absorb: shimmer
write("shield.wav", mix(sweep(700, 1300, 0.3, "sine", 1.2), sweep(705, 1310, 0.3, "sine", 1.2)), 0.5)
# Nova bomb: rumble + falling sweep
write("bomb.wav", mix(noise(1.0, 1.4, 0.85), sweep(400, 40, 1.0, "sine", 1.2)), 0.85)
# Boss warning: two-tone alarm
write("warning.wav", seq(*[sweep(f, f, 0.22, "square", 0.3) for f in (440, 330, 440, 330, 440, 330)]), 0.5)
# Wave start / cleared jingle
write("wave.wav", seq(sweep(392, 392, 0.1, "sine", 0.6), sweep(523, 523, 0.1, "sine", 0.6), sweep(659, 659, 0.22, "sine", 1.2)), 0.55)
# Menu click
write("click.wav", sweep(900, 700, 0.04, "sine", 1.0), 0.4)
print("done")
