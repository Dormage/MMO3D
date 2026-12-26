"""Render deterministic mono weapon contacts. Run from repo root with NumPy and SciPy."""
from pathlib import Path
import numpy as np
from scipy.io.wavfile import read, write
from scipy.signal import butter, sosfilt, resample_poly, fftconvolve

RATE = 44100
OUT = Path("assets/audio/impacts")
# Contact shape, random seed, body resonance, secondary contacts in ms.
PROFILES = {
    "arming_sword": ("cut", 655, 119, [0, 29]),
    "katana": ("slice", 986, 152, [0, 18]),
    "longsword": ("cut", 474, 88, [0, 47]),
    "scimitar": ("slice", 762, 128, [0, 38, 65]),
    "flail": ("chain", 416, 79, [0, 51, 84, 105]),
    "mace": ("blunt", 308, 65, [0]),
    "waraxe": ("chop", 367, 73, [0, 33]),
    "trident": ("pierce", 883, 139, [0, 15, 31]),
    "scythe": ("slice", 515, 94, [0, 70]),
    "long_spear": ("pierce", 725, 105, [0]),
    "great_bow": ("arrow", 572, 91, [0, 36]),
    "recurve_bow": ("arrow", 1147, 159, [0, 21]),
    "curse_staff": ("shadow", 339, 84, [0, 78]),
    "loop_staff": ("ember", 632, 123, [0, 34, 87]),
    "s_staff": ("ice", 925, 145, [0, 43, 62]),
}


# Trimmed Sound foley, kept outside the exported Godot assets.
FOLEY = Path(__file__).with_name("armor_foley")
# dominant contact, steel playback rate, clash level, body pitch, boom level
ARMOR = {
    "arming_sword": ("snap", .84, .64, 87, .50),
    "katana": ("snap", 1.05, .72, 99, .42),
    "longsword": ("dent", .73, .69, 73, .61),
    "scimitar": ("slam", .92, .63, 91, .49),
    "flail": ("dent", .68, .49, 68, .66),
    "mace": ("slam", .54, .42, 59, .79),
    "waraxe": ("dent", .62, .60, 65, .71),
    "trident": ("snap", .88, .53, 89, .46),
    "scythe": ("dent", .79, .58, 76, .52),
    "long_spear": ("slam", .96, .55, 94, .47),
    "great_bow": ("slam", .86, .36, 80, .50),
    "recurve_bow": ("snap", 1.13, .32, 104, .39),
    "curse_staff": ("dent", .58, .38, 63, .67),
    "loop_staff": ("slam", .70, .44, 75, .61),
    "s_staff": ("snap", 1.04, .52, 86, .54),
}


def armor_hit(weapon, take):
    shape, seed, _, contacts = PROFILES[weapon]
    main, speed, metal, bass, weight = ARMOR[weapon]
    rng = np.random.default_rng(seed + take)
    t = np.arange(int(RATE * .66)) / RATE
    mix = np.zeros_like(t)

    def layer(name, gain, rate, delay=0, low=45, high=13000, decay=0):
        _, pcm = read(FOLEY / (name + ".wav"))
        y = resample_poly(pcm.astype(float), 100, round(rate * 100))
        y = sosfilt(butter(2, [low, high], btype="bandpass", fs=RATE, output="sos"), y)
        offset = round(delay * RATE)
        y = y[:len(t)-offset]
        envelope = np.exp(-decay*t[:len(y)])
        mix[offset:offset+len(y)] += gain * envelope * y / max(abs(y))

    # Stagger contact, buckling plate, and loose fittings by a few ms.
    speed *= (1, .93, 1.06)[take]
    bodies = ["snap", "slam", "dent"]
    body = bodies[(bodies.index(main) + take) % 3]
    layer(body, .95, .63 + bass/315, high=5900)
    layer(main, .52, .57 + .04*take, .012, high=980)
    bright = "scrape" if shape in ("slice", "chop", "chain") else "clash"
    if take == 1:
        bright = "clash" if bright == "scrape" else "scrape"
    layer(bright, metal, speed, rng.uniform(.002, .015), low=620,
          decay=7 if shape in ("arrow", "blunt", "pierce") else 2)
    layer("mail", .12, speed*.88, rng.uniform(.123, .19), low=800)
    for delay in contacts[1:]:
        layer("mail" if shape == "chain" else "scrape", metal*.45,
              rng.uniform(.68, 1.22), delay*.001, low=1000, decay=16)

    # Short low-end pressure pulse with harmonics audible on laptop speakers.
    phase = 2*np.pi*bass*(t + .025*(1-np.exp(-58*t)))
    boom = np.sin(phase) + .36*np.sin(2*phase) + .17*np.sin(3*phase)
    mix += weight * boom * (1-np.exp(-t*210)) * np.exp(-t*13)
    if shape in ("ice", "ember", "shadow"):
        layer("clash", .21, {"ice": 1.27, "ember": .69, "shadow": .39}[shape], .066)
    elif shape == "arrow":
        mix += .19*np.sin(phase*3.1)*np.exp(-24*t)
    # Early reflections glue the layers together without a long reverb tail.
    ir = rng.normal(size=len(t))*np.exp(-t*17)*(t > .021)
    ir = sosfilt(butter(2, 4100, fs=RATE, output="sos"), ir)
    mix += .22*fftconvolve(mix, ir)[:len(t)] / np.linalg.norm(ir)
    mix = np.tanh(mix * .31 / mix[:RATE//8].std())
    mix *= np.minimum(1,t*2000)*np.minimum(1,(t[-1]-t)*22)
    return (mix * 29000 / max(abs(mix))).astype("<i2")


# Mix existing game sounds offline so each strike only occupies one voice.
# The spring excerpt is 1.65–3.15 s of assets/worlds/island/dragon_spring.ogg.
AUDIO = OUT.parent
SPRING = Path(__file__).with_name("monster_foley") / "spring.wav"


def monster_hit(weapon, take):
    shape, seed, body, contacts = PROFILES[weapon]
    rng = np.random.default_rng(seed + take)
    t = np.arange(int(RATE * .59)) / RATE
    mix = np.zeros_like(t)
    speed = (body / 100) ** .42 * (1., .91, 1.09)[take]

    def layer(source, level, pitch, delay=0, start=0, length=.48,
              low=45, high=13000, decay=0, reverse=False):
        if isinstance(source, str):
            source = AUDIO / (source + ".wav")
        rate, pcm = read(source)
        audio = pcm[round(start*rate):round((start+length)*rate)].astype(float)
        if audio.ndim == 2:
            audio = audio.mean(axis=1)
        if reverse:
            audio = audio[::-1]
        audio = resample_poly(audio, 100, round(100 * pitch * rate / RATE))
        audio = sosfilt(butter(2, [low, high], btype="bandpass", fs=RATE, output="sos"), audio)
        offset = round(delay * RATE)
        audio = audio[:len(t)-offset]
        age = t[:len(audio)]
        fade = np.minimum(1, age*1400) * np.minimum(1, age[::-1]*65)
        mix[offset:offset+len(audio)] += level * audio * fade * np.exp(-age*decay) / max(abs(audio))

    # Isolate the padded thump beneath the steel. Rotate the source and
    # stagger the surface transient, with a second low layer for heavy blows.
    pad = ("slam", "snap", "dent")[(seed + take) % 3]
    layer(FOLEY / (pad + ".wav"), .89, speed*.88, high=730, decay=6)
    layer("legacy/combat/enemy_hit", .53, speed*.79, rng.uniform(.002, .012),
          length=(.064, .093, .125)[take], high=6600, decay=10)
    layer("skill_crush", .71 if body < 90 else .42, speed*.93, .009, high=425, decay=5)
    layer(SPRING, .32, speed*(1.9,1.34,1.56)[take], .035, start=(.08,.54,.91)[take],
          length=.36, low=610, decay=20 if shape=="arrow" else 10)

    if shape in ("cut", "slice", "chop"):
        # A long trailing edge on the scythe, a short leading edge on katana.
        layer("skill_cut", .65, speed*(1.1,1.55,1.28)[take], low=920, decay=3)
        layer("legacy/weapons/"+weapon+"_attack", .47, speed*1.16,
              contacts[1]*.001, length=.145, low=1250, decay=6, reverse=True)
        for i in range(2 + take):
            layer("legacy/combat/enemy_hit", .47*.76**i, rng.uniform(.61, 1.48)*speed,
                  contacts[1]*.001 + i*.027/speed, start=.018, length=.061, low=710, decay=14)
        if weapon in ("scythe", "longsword", "waraxe"):
            layer("skill_cut", .31, .75*speed, .035, start=.052, low=430, decay=6)
    if shape in ("blunt", "chain", "chop"):
        # A cluster of short cracks after the main blow. Filter out the
        # low boom and take only the leading edge of the shatter effect.
        layer("rimefang_paw", .66, speed*.9, high=890, decay=10)
        if shape == "blunt":
            layer("vorrakh_maw", .86, .73, .008, high=290, decay=11)
            layer("azure_bolt", .44, speed, .048, start=.084, length=.126, low=740, decay=10)
        for i, ms in enumerate([7, 26, 61, 97] if shape != "chain" else contacts):
            layer("skill_shatter" if i == 0 else "legacy/combat/player_hit",
                  .94*.84**i, speed*rng.uniform(.64, 1.23), ms*.001*rng.uniform(.8, 1.24),
                  length=.046, low=720, decay=22)
        if shape == "chain":
            layer("skill_crush", .48, .88, .096, high=1200, decay=16)
            layer(FOLEY / "mail.wav", .21, .92, .099, low=1400)
    elif shape in ("pierce", "arrow"):
        for i, ms in enumerate(contacts):
            layer("legacy/combat/player_hit", .8*.68**i, speed*(.97,1.22,1.51)[take], ms*.001, decay=25)
        if shape == "arrow":
            layer("legacy/weapons/"+weapon+"_attack", .39, speed*.67, .022,
                  start=.09, length=.16, high=1500, decay=12)
        else:
            layer("skill_cut", .42, speed*1.67, low=1750)
    elif shape in ("ice", "ember", "shadow"):
        effect = {"shadow":"veyl_lash", "ice":"azure_bolt", "ember":"kharoz_verdict"}[shape]
        layer(effect, .66, speed*1.2, .007, low=170, decay=6)
        layer("legacy/weapons/"+weapon+"_attack", .29, speed, .04, decay=5)

    mix = np.tanh(mix * .31 / mix[:RATE//8].std())
    mix *= np.minimum(1, (t[-1]-t)*24)
    return (mix * 29000 / max(abs(mix))).astype("<i2")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name in PROFILES:
        for take, suffix in enumerate(["", "_2", "_3"]):
            write(OUT / f"{name}_flesh{suffix}.wav", RATE, monster_hit(name, take))
            write(OUT / f"{name}_armor{suffix}.wav", RATE, armor_hit(name, take))
