"""Bake combat cues from the game's samples and trimmed Sound magic/earth effects."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.io.wavfile import read, write
from scipy.signal import butter, sosfilt, resample_poly

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT/'assets/audio'
OUT = AUDIO/'skills'
RATE = 44100


@lru_cache(None)
def source(name):
    if name in ('glint','blink','rift','shards'):
        folder = ROOT/'tools/skill_foley'
    elif name in ('snap','scrape','slam','mail','dent','clash'):
        folder = ROOT/'tools/armor_foley'
    else:
        folder = AUDIO
    rate, pcm = read(folder/(name+'.wav'))
    y = pcm.astype(float)
    if y.ndim > 1:
        y = y.mean(axis=1)
    return resample_poly(y, RATE, rate)


class Mix:
    def __init__(self, seconds):
        self.t = np.arange(round(seconds*RATE))/RATE
        self.y = np.zeros_like(self.t)

    def add(self, name, gain=1., pitch=1., delay=0, start=0, duration=None, reverse=False,
            low=55, high=13000, decay=0):
        offset = round(delay*RATE)
        x = source(name)[round(start*RATE):]
        if duration:
            x = x[:round(duration*RATE)]
        if reverse:
            x = x[::-1]
        x = resample_poly(x, 100, round(pitch*100))[:len(self.t)-offset]
        x = sosfilt(butter(2,[low,high],fs=RATE,btype='bandpass',output='sos'),x)
        t = self.t[:len(x)]
        env = np.minimum(1,t*500)*np.minimum(1,t[::-1]*20)*np.exp(-t*decay)
        self.y[offset:offset+len(x)] += gain*x*env/max(abs(x))

    def pulse(self, hz, end, gain, duration, delay=0, attack=.006):
        t = np.clip(self.t-delay, 0, duration)
        phase = 2*np.pi*t*(hz + .5*(end-hz)*t/duration)
        env = np.minimum(1,t/attack)*np.exp(-4*t/duration)*np.minimum(1,(duration-t)*16)
        self.y += gain*env*(np.sin(phase)+.23*np.sin(phase*2.01))

    def save(self, name, rise=False):
        y = self.y
        if rise:
            y *= .08+.92*(self.t/self.t[-1])**1.3
        y = np.tanh(y*.24/max(y.std(),.07))
        y *= np.minimum(1,self.t*500)*np.minimum(1,self.t[::-1]*(38 if rise else 8))
        write(OUT/(name+'.wav'),RATE,(y*min(28600/max(abs(y)),5100/y.std())).astype('<i2'))


def weapons():
    # Separate blade travel from the contact sound, which is chosen on damage.
    for name, rate, cuts, accent in [
        ('rend',.89,[0,.081],'snap'), ('flurry',1.42,[0,.072,.149],'scrape'),
        ('execute',.63,[0,.142],'dent'), ('gouge',1.18,[0,.053],'clash'),
        ('harvest',.56,[0,.096,.226],'veyl_lash'), ('lunge',1.34,[0],'snap'),
        ('impale',1.27,[0,.051,.108],'mail'), ('waraxe_blood_rush',.8,[0,.135],'rift')]:
        m = Mix(.52 if rate>1 else .76)
        for i, time in enumerate(cuts):
            m.add('skill_cut',1/(1+i*.27),rate*(1+.16*i),time)
        m.add(accent,.48,rate, .04, low=380, decay=6)
        m.pulse(185*rate,42,.49,.35)
        if name == 'harvest':
            m.add('shards',.44,.68,.14)
        if name == 'waraxe_blood_rush':
            m.add('kharoz_verdict',.54,1.48,decay=4)
        m.save(name)
    for name, rate, head in [('bonk',.81,'rimefang_paw'),('shatter',1.09,'skill_shatter'),
                              ('aspis_shield_slam',.75,'shield_clang')]:
        m = Mix(.72)
        m.add('skill_cut',.9,rate)
        m.add(head,.71,rate,.074,decay=4)
        if name == 'shatter':
            for j in range(3):
                m.add('mail',.48,1+.14*j,j*.078)
        m.pulse(141,38,.68,.48,.052)
        m.save(name)
    for name, rate in [('gbow_confident_shot',.79),('rbow_silencing_arrow',1.39)]:
        m = Mix(.65)
        m.add('skill_cut',.86,rate*1.35)
        m.add('snap',.53,rate*1.5,high=3500,decay=13)
        m.pulse(343*rate,112*rate,.39,.45)
        m.pulse(1170*rate,590*rate,.12,.35,.055)
        if rate>1:
            m.add('glint',.3,1.68,.04,start=.27,decay=4)
        m.save(name)
    for name, main, tail, rate in [('life_fracture','veyl_lash','vorrakh_umbra',.85),
                                   ('firebolt','kharoz_verdict','rift',1.34),
                                   ('dstaff_entangling_roots','rift','shards',1.07)]:
        m = Mix(.96)
        m.add(main,.85,rate,decay=3)
        m.add(tail,.58,rate,.062,decay=2)
        m.add('skill_cut',.65,rate)
        if name == 'dstaff_entangling_roots':
            for j in range(4):
                m.add('snap',.34,.83+j*.16,j*.074,low=660,decay=16)
        if name == 'life_fracture':
            m.add('glint',.55,.56,.14,start=.22, duration=.4, reverse=True)
        m.pulse(215*rate,58,.46,.49)
        m.save(name)


def equipment():
    for name, rate, accent in [
        ('round_bash',1.22,'clash'), ('tower_wall',.62,'dent'),
        ('kite_guarded_advance',.9,'skill_cut'), ('phelmet_iron_will',.8,'shards'),
        ('mail_hauberk_revenge',1.14,'veyl_lash'), ('plate_chestplate_guardian',.68,'glint'),
        ('pleggings_brace',.78,'slam')]:
        m = Mix(.85)
        m.add('shield_clang',.52,rate, decay=4)
        m.add(accent,.75,rate,.025,decay=2)
        m.add('mail',.38,rate,.13)
        m.pulse(196*rate,85*rate,.49,.55)
        if accent in ('glint','shards'):
            m.pulse(622*rate,624*rate,.21,.65,.085)
        m.save(name)
    for name, rate, ticks in [('lboots_dash',1.29,[0]), ('mboots_run_away',1.55,[0,.11]),
                              ('pboots_charge',.82,[0,.125,.23]), ('lhelmet_hunters_speed',1.09,[0,.07,.17])]:
        m = Mix(.6)
        for i, delay in enumerate(ticks):
            m.add('skill_cut',.83,rate+i*.18,delay)
        m.add('mail' if name[0] in 'mp' else 'glint',.39,rate,.047,decay=4)
        m.pulse(98,180*rate,.41,.38)
        m.save(name)
    for name, base, steps, accent in [
        ('chood_focus',330,[1,1.5],'glint'), ('coif_cleanse',523,[1,1.25,2],'shards'),
        ('robe_time_skip',415,[2,1.5,1.25,1],'blink'), ('tunic_vanish',208,[1.5,.75],'skill_cut'),
        ('pants_haste',392,[1,1.125,1.5],'glint'), ('life_charge',196,[1,1.5,1],'veyl_rattle'),
        ('leggings_kick',294,[1,1.25,1.5],'glint'), ('shoes_blink',587,[1,2],'blink')]:
        m = Mix(1.02 if name != 'shoes_blink' else .58)
        m.add(accent,.72,base/440+.24,decay=3)
        m.add('skill_cut',.52,base/440+.44)
        if name in ('robe_time_skip','tunic_vanish'):
            m.add('rift',.52,.98,start=.12,duration=.45,reverse=True,decay=2)
        for i, step in enumerate(steps):
            m.pulse(base*step,base*step*1.012,.27,.54,.04+i*.089,.024)
        m.save(name)


def bosses():
    for name, main, tail, rate in [
        ('orivane','scrape','shards',1.29), ('prismarch','rift','rimefang_paw',.73),
        ('eclipse_seraph','clash','glint',.93), ('vesperion','veyl_lash','rift',.64)]:
        if name != 'vesperion':
            m = Mix(2.2)
            if name == 'prismarch':
                m.add('rift',.92,.83,start=.36,duration=1.8,reverse=True,high=2000)
                m.add('rimefang_paw',.68,.64,delay=.14,duration=1.3,reverse=True)
            elif name == 'orivane':
                m.add('glint',.68,.96)
                for j in range(10):
                    at = 2.12*(1-(1-j/10)**1.37)
                    m.add('skill_cut',.43,.67+.08*j,at)
                    m.add('shards',.39,1.1+j*.077,at,decay=11)
            else:
                m.add('glint',.5,.87,reverse=True)
                for hz in [165,247,330,415]:
                    m.pulse(hz,hz*1.35,.47,6.,attack=.44)
            m.add('skill_charge',.37,.35)
            m.save(name+'_charge',True)
        for role in (['attack'] if name=='vesperion' else ['attack','nova','reap'] if name=='orivane' else ['attack','nova']):
            big = role == 'nova'
            m = Mix(2.45 if big else 1.16)
            m.add(main,.92,rate,decay=1.25)
            m.add(tail,.71,rate,.063,decay=.85)
            m.pulse(126*rate,34,.78,.85 if big else .52)
            if name == 'orivane':
                for i in range(8 if big else 3):
                    m.add('skill_shatter',.53/(1+.24*i),1.1+.14*i,.072*i,low=900)
                if role=='reap':
                    m.add('skill_cut',.85,.56,.14)
            if name == 'eclipse_seraph':
                for i, hz in enumerate([220,330,440,554]):
                    m.pulse(hz,hz*1.008,.3,1.51,i*.039,.08)
            if big:
                m.add('rift',.82,rate*.92,.012,decay=.72)
                m.add('vorrakh_nova',.62,.92,.026,high=500,decay=1.5)
            m.save(name+'_'+role)


def raid():
    m = Mix(2.4)
    m.add('vorrakh_inhale',.93,.7)
    m.add('rift',.52,.9,start=.22,duration=2.1,reverse=True)
    m.save('black_dragon_charge',True)
    for skill, main, detail, rate in [
        ('rend','ossivar_cleave','scrape',1.55),
        ('breath','rimefang_maw','kharoz_verdict',1.12),
        ('nova','vorrakh_nova','rift',.81),
        ('call_brood','rimefang_howl','glint',.87),
        ('wingstorm','skill_cut','ossivar_draw',.72),
        ('landing','rift','vorrakh_maw',.94)]:
        m = Mix(1.02 if skill=='rend' else 2.25)
        m.add(main,.95,rate,decay=.89)
        m.add(detail,.68,rate,.052,decay=1.1)
        if skill=='wingstorm':
            for j in range(5):
                m.add('skill_cut',.85,.35+j*.055,.28*j)
                m.pulse(94,35,.49,.59,.28*j)
        elif skill=='call_brood':
            for j in range(3):
                m.add('rimefang_howl',.35,1.51+j*.18,.28+j*.21)
        else:
            m.pulse(95*rate,35,.76,.62)
        m.save('black_dragon_'+skill)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    weapons()
    equipment()
    bosses()
    raid()
