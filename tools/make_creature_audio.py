"""Bake the recorded growl and nine snap transients into mono creature contacts."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, resample_poly, fftconvolve

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/audio/creatures'
# Voice type, playback rate, transient index, body resonance Hz, successive hit delays ms.
PROFILES = {
    'bear': ('roar', .77, 5, 68, [85]),
    'bear_cub': ('roar', 1.52, 4, 168, [94]),
    'wolf': ('roar', 1.19, 2, 114, [52]),
    'gloomfang': ('roar', .91, 6, 85, [91, 133]),
    'black_dragon_brood_fire': ('roar', .82, 8, 102, [47, 105]),
    'black_dragon_brood_frost': ('roar', 1.07, 3, 135, [32, 75]),
    'black_dragon_brood_thunder': ('roar', 1.26, 5, 95, [21, 43, 82]),
    'spire_drake': ('roar', 1.39, 7, 126, [58]),
    'piglet': ('grunt', 1.86, 4, 192, [130]),
    'lamb': ('grunt', 1.65, 1, 142, []),
    'duck': ('grunt', 2.26, 8, 320, [105]),
    'elephant_calf': ('grunt', 1.44, 6, 155, [60]),
    'mama_elephant': ('grunt', .85, 7, 88, [87]),
    'papa_elephant': ('grunt', .59, 5, 61, [106, 170]),
    'mole': ('grunt', 1.28, 0, 115, [37, 91]),
    'crystal_crocodile': ('grunt', .69, 4, 76, [55]),
    'slagback': ('grunt', .95, 6, 109, [65, 106]),
    'bee': ('wing', 1.89, 8, 245, [14, 26, 40, 58]),
    'peacock': ('wing', 1.46, 1, 258, [41, 98]),
    'knellwing': ('wing', .89, 0, 134, [86, 148, 225]),
    'vesper_owl': ('wing', 1.06, 3, 175, [74, 145]),
    'vampire_countess': ('wing', 1.24, 4, 188, [38, 72, 152, 195]),
    'opal_cobra': ('hiss', 1.38, 6, 219, [35]),
    'crystal_serpent': ('hiss', 1.62, 3, 283, [78, 159]),
    'gloamstalker': ('hiss', .83, 7, 118, [82]),
    'bilewraith': ('ghost', .68, 0, 131, [90, 156]),
    'khepra': ('ghost', .96, 7, 186, [107]),
    'sirocco': ('ghost', 1.13, 2, 154, [55, 134, 219]),
    'road_hexer': ('ghost', .87, 4, 222, [130]),
    'aurora_ray': ('ghost', 1.29, 1, 260, [82, 193]),
    'aetherling': ('ghost', 1.72, 3, 333, [68, 141]),
    'ice_queen': ('ghost', 1.04, 8, 288, [28, 110]),
    'veilbloom': ('ghost', 1.48, 6, 242, [94]),
    'pyre_herald': ('hiss', .64, 5, 102, [41, 91, 147]),
    'cinder_eye': ('hiss', 1.05, 0, 202, [31, 69]),
    'golem1': ('stone', .43, 5, 66, [76, 158, 232]),
    'golem2': ('stone', .64, 6, 118, [51, 96, 170]),
    'golem3': ('stone', .51, 7, 83, [34, 102]),
    'cindermaw': ('stone', .56, 4, 72, [93, 164]),
    'maw_of_dust': ('stone', .71, 0, 79, [45, 80, 146, 202]),
    'tideclaw': ('shell', .68, 7, 112, [66]),
    'cinderclasp': ('shell', 1.08, 4, 195, [48]),
    'sun_scarab': ('shell', .89, 1, 144, [36, 79]),
    'glass_stinger': ('shell', 1.51, 2, 364, [24, 61]),
    'dune_reaver': ('shell', .97, 6, 124, [98]),
    'deer': ('shell', 1.16, 8, 164, [44, 127]),
    'cloudhart': ('shell', .79, 3, 138, [53, 117]),
    'road_breaker': ('steel', .62, 4, 91, [35, 91]),
    'road_warden': ('steel', .78, 7, 122, [63]),
    'road_knife': ('steel', 1.33, 2, 235, [105]),
    'road_bowyer': ('steel', 1.56, 0, 180, []),
    'giltwatch': ('steel', 1.22, 8, 312, [37]),
    'mire_harrower': ('steel', .87, 5, 109, [49, 93]),
    'siltmaw': ('steel', .75, 6, 128, [72, 116]),
}

RATE = 44100
SNAPS = [2.38, 3.60, 4.81, 6.00, 7.30, 8.00, 8.7, 10.05, 11.45]


def render(source, kind, rate, index, hz, delays):
    t = np.arange(int(.98*RATE))/RATE
    mix = np.zeros_like(t)

    def layer(start, duration, speed, gain, delay=0, band=(50, 12500), reverse=False):
        at = np.arange(int(duration*RATE))/RATE
        # Slight falling pitch as the jaw, blade or wing decelerates.
        times = start + speed * (at - .11 * at**2/duration)
        clip = np.interp(times*RATE, np.arange(len(source)), source, right=0)
        clip = sosfilt(butter(2, band, fs=RATE, btype='bandpass', output='sos'), clip)
        if reverse:
            clip = clip[::-1]
        clip *= np.minimum(1, at/.003)*np.minimum(1, (duration-at)/(.22*duration))
        offset = round(delay*RATE/1000)
        mix[offset:offset+len(at)] += gain*clip/max(1, np.max(abs(clip)))

    for n, delay in enumerate([0]+delays):
        speed = rate*(1+.11*n)
        layer(SNAPS[(index+n)%len(SNAPS)], .27/speed, speed, .76*.63**n, delay)
    if kind in ('roar', 'grunt'):
        layer(.17 if kind=='roar' else .51, min(.94, (.99 if kind=='roar' else .45)/rate),
              rate, 1.15, band=(50, 5400))
    elif kind in ('wing', 'hiss', 'ghost'):
        layer(.19, min(.88,.81/rate), rate, .95, band=(1750 if kind=='hiss' else 340, 11200),
              reverse=kind=='ghost')
        if kind=='wing':
            mix *= .73+.27*np.cos(2*np.pi*hz*t*(.08 if hz!=245 else 1))
    else:
        layer(.205, .35, rate, .46, band=(70, 850 if kind=='stone' else 4100))

    # Excite short resonances with the recorded attack, longer on metal and magic.
    tail = .048 if hz < 125 else .023
    impulse = np.exp(-t/tail)*(np.sin(2*np.pi*hz*t*(1.15-.6*t))+.32*np.sin(2*np.pi*hz*2.71*t))

    body = fftconvolve(mix, impulse)[:len(t)]
    mix += (.45 if hz < 125 else .16)*body/max(1, np.max(abs(body)))
    mix *= np.minimum(1,(t[-1]-t)/.055)
    mix = np.tanh(mix*1.6)
    return np.int16(mix * (26000/np.max(abs(mix))))


if __name__ == '__main__':
    sr, samples = wavfile.read(Path(__file__).parent/'foley/creatures.wav')
    source = resample_poly(samples.mean(axis=1), RATE, sr)
    OUT.mkdir(exist_ok=True, parents=True)
    for species, profile in PROFILES.items():
        wavfile.write(OUT/(species+'.wav'), RATE, render(source,*profile))
