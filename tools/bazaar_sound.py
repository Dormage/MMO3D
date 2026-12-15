"""Bake the desert breeze and brass chime loop with NumPy and GStreamer."""
from pathlib import Path
import subprocess
import numpy as np

out = Path(__file__).resolve().parents[1] / "assets/worlds/desert_town"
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


gust = 0.62+0.21*np.cos(t*np.pi*0.3)+0.13*np.sin(t*np.pi*0.7)
air = noise(86,365)*0.43*gust+noise(500,3200)*0.17*gust**2
for i in [1.3,1.58,5.4,8.64,9.3,14.01,14.35,15.2]:
    pitch = rng.choice([587,659,880,988,1175])
    for ratio, gain in [(1,0.21),(2.02,0.07),(3.14,0.035)]:
        air += gain*tone(pitch*ratio,i,0.92/ratio,0.012)
save("caravan",air)
