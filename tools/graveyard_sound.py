"""Bake the graveyard bell and wind loop with NumPy and GStreamer."""
from pathlib import Path
import subprocess
import numpy as np

out = Path(__file__).resolve().parents[1] / "assets/worlds/graveyard"
sr, duration = 32000, 20
n = sr * duration
t = np.arange(n) / sr
rng = np.random.default_rng(1081)


def noise(lo, hi):
    f = np.fft.rfftfreq(n, 1 / sr)
    spectrum = np.fft.rfft(rng.standard_normal(n))
    spectrum *= (1 - np.exp(-(f / lo)**4)) * np.exp(-(f / hi)**2)
    signal = np.fft.irfft(spectrum)
    return signal / signal.std()


def tone(hz, offset, decay, attack=0.02, glide=0):
    age = (t-offset) % duration
    env = (1-np.exp(-age/attack))*np.exp(-age/decay)
    return env*np.sin(2*np.pi*(hz*age+glide*age**2))


def save(name, y):
    gain = min(0.13 / y.std(), 0.88 / np.abs(y).max())
    subprocess.run(["gst-launch-1.0", "-q", "fdsrc", "!", "rawaudioparse",
                    "pcm-format=s16le", "sample-rate=32000", "num-channels=1",
                    "!", "audioconvert", "!", "vorbisenc", "quality=0.38", "!",
                    "oggmux", "!", "filesink", "location="+str(out/(name+".ogg"))],
                   input=(y*gain*32767).astype("<i2").tobytes(), check=True)


air = noise(76,460)*(0.34+0.08*np.cos(t*np.pi*0.3))+0.07*noise(700,2100)
for at in [0.6, 4.1]:
    for pitch, level in [(130.8,1.1),(261.6,0.65),(311,0.39),(391.8,0.21),(544,0.17),(701.4,0.07)]:
        air += level*tone(pitch,at,2.45,0.012)
for at in [11.0,11.67,15.2]:
    call = tone(522,at,0.2,0.057,-78)
    air += call*(0.6+0.19*noise(38,88))
save("vespers",air)
