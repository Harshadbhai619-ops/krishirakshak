"""Generate the deterrent sound files (no downloads needed).

Run once:  python make_sounds.py

Creates static/sounds/siren.wav, crackers.wav, horn.wav.
Replace any of them with a real recording of the same name if you prefer.
"""

import math
import os
import struct
import wave

SR = 22050
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "sounds")


def write_wav(name, samples):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32000)) for s in samples
        )
        w.writeframes(frames)
    print(f"  created {path}  ({len(samples)/SR:.1f}s)")


def siren(seconds=3.0):
    """Rising/falling two-tone police siren."""
    out = []
    phase = 0.0
    for i in range(int(SR * seconds)):
        t = i / SR
        f = 700 + 500 * math.sin(2 * math.pi * 0.8 * t)   # sweep 200-1200 Hz
        phase += 2 * math.pi * f / SR
        out.append(0.55 * math.sin(phase) + 0.2 * math.sin(2 * phase))
    return out


def crackers(seconds=3.0):
    """Firecracker bursts - sharp noise pops with decay."""
    import random

    random.seed(7)
    n = int(SR * seconds)
    out = [0.0] * n
    pos = 0
    while pos < n:
        burst = int(SR * random.uniform(0.05, 0.14))
        for j in range(burst):
            if pos + j >= n:
                break
            decay = math.exp(-9 * j / burst)
            out[pos + j] = random.uniform(-1, 1) * decay * 0.95
        pos += burst + int(SR * random.uniform(0.04, 0.22))
    return out


def horn(seconds=3.0):
    """Low, loud tractor/air-horn blast - good for large animals."""
    out = []
    for i in range(int(SR * seconds)):
        t = i / SR
        env = min(1.0, t / 0.08) * min(1.0, (seconds - t) / 0.15)
        pulse = 1.0 if (t % 0.9) < 0.6 else 0.0
        s = (
            0.5 * math.sin(2 * math.pi * 180 * t)
            + 0.3 * math.sin(2 * math.pi * 270 * t)
            + 0.2 * math.sin(2 * math.pi * 360 * t)
        )
        out.append(s * env * pulse)
    return out


if __name__ == "__main__":
    print("Generating deterrent sounds...")
    write_wav("siren.wav", siren())
    write_wav("crackers.wav", crackers())
    write_wav("horn.wav", horn())
    print("Done.")
