"""Render seamless original 20 s ambience stems. Requires NumPy and GStreamer."""
from pathlib import Path
import subprocess
import numpy as np

out = Path(__file__).resolve().parents[1] / "assets/worlds/island"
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


gust = np.sin(2*np.pi*t/5)+0.6*np.cos(2*np.pi*t/4)
wind = noise(95,530)*(0.65+0.16*gust)+noise(1350,4600)*(0.11+0.045*gust)
for at in [2, 2.24, 11.6, 12.1, 12.35]:
    wind += 0.26*tone(2150, at, 0.074, 0.025, 1500)
save("highwind", wind)

glass = 0.1*noise(270,1000)
for at, hz in zip([0,2.1,2.55,5,8,11,11.38,15,17.4],[660,990,1320,880,550,660,825,1100,990]):
    for ratio, level in [(1,1),(1.003,0.42),(2.71,0.18)]:
        glass += level*tone(hz*ratio,at,1.35)
save("prism_chimes",glass)

water = 0.55*noise(340,2250)*(1+0.21*gust)+0.45*noise(65,205)
for at in rng.uniform(0,20,78):
    water += tone(rng.uniform(490,1300),at,0.042,0.004,1250)
for at in [1,9,15]:
    water += 0.85*tone(116,at,1.1,0.45,-6)
save("dragon_spring",water)

choir = 0.09*noise(140,650)
for j,hz in enumerate([110,165,220,329.65,440,554.35]):
    for detune in [-0.35,0,0.55]:
        phase = 2*np.pi*((hz+detune)*t+0.06*np.sin(t*np.pi*0.7+j))
        choir += (0.25+0.15*np.cos(t*np.pi*0.2+j))*np.sin(phase)
for at in [1,11]:
    choir += tone(220,at,2.1)+0.4*tone(602,at,1.8)
save("eclipse_choir",choir)

# Tileable density and sun-facing gradient for the cloud deck and ground mist.
from scipy.ndimage import gaussian_filter
from PIL import Image

field = np.zeros((512,512))
for octave, radius in enumerate([39,18,8,4,2,1]):
    layer = gaussian_filter(rng.normal(size=field.shape),radius,mode="wrap")
    field += layer/layer.std()*0.61**octave
density = 0.5+0.16*field
light = 0.5+(density-np.roll(density,(6,4),(0,1)))*1.6
Image.fromarray((np.clip(np.stack([density,light,density],2),0,1)*255).astype("uint8")).save(out/"vapor.png")

