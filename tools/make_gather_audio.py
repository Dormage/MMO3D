"""Render the pickaxe and axe contacts. Run from repo root with NumPy and SciPy."""
from pathlib import Path
import numpy as np
from scipy.io.wavfile import read, write
from scipy.signal import butter, resample_poly, sosfilt

RATE = 44100
OUT = Path("assets/audio/impacts")
FOLEY = Path(__file__).with_name("armor_foley")
# Ringing partials of a steel head on rock, and the hollow knock of a trunk.
STEEL = [(1840, .5, 26), (2790, .34, 34), (4310, .22, 46), (6120, .12, 60)]
WOOD = [(168, .9, 24), (311, .7, 32), (548, .45, 44), (930, .22, 62)]


def contact(kind, take, final=False):
    rng = np.random.default_rng((71 if kind == "ore" else 23) + take + 10*final)
    t = np.arange(int(RATE * (.75 if final else .42))) / RATE
    mix = np.zeros_like(t)
    speed = (1, .94, 1.07)[take]

    def grit(low, high, level, decay, at=0.):
        y = sosfilt(butter(2, [low, high], btype="bandpass", fs=RATE, output="sos"), rng.normal(size=len(t)))
        age = t - at
        mix[:] += level * y / y.std() * np.where(age > 0, np.exp(-np.maximum(age, 0)*decay), 0)

    def foley(name, level, pitch, decay, low, high):
        rate, pcm = read(FOLEY / (name + ".wav"))
        y = pcm.astype(float)
        y = y.mean(axis=1) if y.ndim == 2 else y
        y = resample_poly(y, 100, round(100 * pitch * rate / RATE))[:len(t)]
        y = sosfilt(butter(2, [low, high], btype="bandpass", fs=RATE, output="sos"), y)
        mix[:len(y)] += level * y / max(abs(y)) * np.exp(-t[:len(y)]*decay)

    for pitch, level, decay in STEEL if kind == "ore" else WOOD:
        pitch *= speed * rng.uniform(.98, 1.02)
        mix += level * np.sin(2*np.pi*pitch*t + rng.uniform(0, 6)) * np.exp(-t*decay)
    if kind == "ore":
        grit(1500, 9000, .34, 75)
        grit(300, 1400, .25, 38)
        foley("clash", .35, 1.25*speed, 16, 900, 12000)
        # Splinters of rock landing.
        for _ in range(4):
            grit(1800, 6000, .05, 120, rng.uniform(.09, .26))
    else:
        grit(500, 4200, .3, 62)
        foley("snap", .5, .72*speed, 18, 90, 3200)
        for _ in range(2):
            grit(900, 3500, .035, 110, rng.uniform(.08, .2))
    if final and kind == "ore":
        for step in range(12):
            grit(250, 3200, rng.uniform(.08, .28)*(1-step/16), rng.uniform(35, 80), .03+step*.045+rng.uniform(0, .02))
    mix = np.tanh(mix*1.1)
    mix *= np.minimum(1, t*4000) * np.minimum(1, (t[-1]-t)*30)
    return (mix * 27000 / max(abs(mix))).astype("<i2")


for name, kind, final in [("pickaxe_ore", "ore", False), ("axe_wood", "wood", False), ("ore_break", "ore", True)]:
    for take in range(3):
        write(OUT / (name + ("", "_2", "_3")[take] + ".wav"), RATE, contact(kind, take, final))
