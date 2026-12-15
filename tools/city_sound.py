"""Bake the Second City wind and bell loop with NumPy and GStreamer."""
from pathlib import Path
import subprocess
import numpy as np

out = Path(__file__).resolve().parents[1] / "assets/worlds/ruins2"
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


air = noise(75,420)*(0.31+0.12*np.cos(np.pi*t*0.3))+noise(760,3100)*0.065
for start in [0.8,5.4,14.4]:
    for ratio, gain in [(1,0.31),(1.51,0.15),(2.03,0.08),(3.8,0.051)]:
        air += gain*tone(196*ratio,start,1.8/ratio,0.035)
for start in [3.4,8.2,12.6,18.3]:
    for i in range(3):
        air += 0.075*tone(1900+270*i,start+i*0.14,0.077,0.032,1100)
save("echoes",air)
