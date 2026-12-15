"""Bake the marsh insects, frogs and brook loop with NumPy and GStreamer."""
from pathlib import Path
import subprocess
import numpy as np

out = Path(__file__).resolve().parents[1] / "assets/worlds/wetlands"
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


air = noise(120,580)*0.45+noise(750,3900)*(0.29+0.07*np.cos(t*np.pi*0.4))
for j in range(120):
    air += 0.62*tone(rng.uniform(490,1250),rng.uniform(0,20),0.041,0.008,2400)
for start in [0.3,1.12,6.6,7.3,12.5,16.3,17.2]:
    pitch = rng.uniform(134,191)
    for k in range(6):
        air += 0.31*tone(pitch,start+k*0.046,0.044,0.004,-110)
        air += 0.53*tone(pitch*2,start+k*0.046,0.035,0.005,-210)
for start in [2.4,4.9,8.9,13.2,15.1,18.9]:
    for j in range(4):
        air += 0.23*tone(2970+155*j,start+0.098*j,0.051,0.011,1160)
save("reed_song",air)
