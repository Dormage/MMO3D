"""Export a --record run from compare_pvp_impacts_live.py. Requires ffmpeg, Pillow and numpy."""
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from compare_pvp_impacts_live import compare

FPS = 30
NAMES = ['Amber', 'Mica', 'Spectator']
LABELS = ['Armor hit', 'Armor hit', 'Block', 'Block', 'Shield break', 'Parry']
FFMPEG = os.getenv('FFMPEG') or shutil.which('ffmpeg')
if not FFMPEG:
    from imageio_ffmpeg import get_ffmpeg_exe
    FFMPEG = get_ffmpeg_exe()


class View:
    def __init__(self, folder, index):
        self.path = folder/f'view{index}'
        self.name = NAMES[index]
        lines = (folder/f'client{index}.log').read_text().splitlines()
        assert 'IMPACT_OK' in lines and any('dropped samples 0' in s for s in lines)
        contacts = [s.split() for s in lines if s.startswith('CONTACT ')]
        self.damage = [int(c[3]) for c in contacts]
        self.hits = np.array([int(c[5])/1000 for c in contacts])
        self.times, samples = np.loadtxt(self.path/'frames.txt', skiprows=1).T
        self.times /= 1e6
        self.pcm = np.fromfile(self.path/'effects.f32', '<f4').reshape(-1, 2)
        assert samples[-1] == len(self.pcm) and np.isfinite(self.pcm).all()
        # The dummy driver mixes a whole block at a time. Timestamp each block
        # start between the two frame polls bracketing its arrival. Fit the
        # device clock once across the take, never snap sounds to the hit log.
        idx = np.nonzero(np.diff(samples)>0)[0]
        block_times = (self.times[idx] + self.times[idx+1])*.5
        self.rate, offset = np.polyfit(block_times-self.times[0], samples[idx], 1)
        self.zero = self.times[0]-offset/self.rate
        nominal = int((self.path/'frames.txt').read_text().splitlines()[0])
        assert abs(self.rate/nominal-1)<.02
        self.size = self.frame(0).size
        print(self.name, self.size, len(self.times), 'frames, mixer Hz', round(self.rate, 1),
              'max frame interval (ms)', round(np.diff(self.times).max()*1000))

    def frame(self, i):
        return Image.open(self.path/f'{i:05d}.jpg')

    def soundtrack(self, start, duration):
        positions = (start-self.zero+np.arange(round(duration*48000))/48000)*self.rate
        assert positions[0] >= 0 and positions[-1] < len(self.pcm)
        data = np.column_stack([np.interp(positions, np.arange(len(ch)), ch) for ch in self.pcm.T])
        peak = np.abs(data).max()
        assert peak > .001
        # A single gain for the whole track preserves the mix within each view.
        data *= .84/peak
        fade = np.linspace(0, 1, 1200)[:,None]
        data[:1200] *= fade
        data[-1200:] *= fade[::-1]
        path = self.path/'trim.f32'
        data.astype('<f4').tofile(path)
        return path


@lru_cache(None)
def font(size, weight='Bold'):
    return ImageFont.truetype(f'Lato-{weight}.ttf', size)


def board(views, impaired):
    surface = Image.new('RGB',(1920,1080),'#0c111c')
    pen = ImageDraw.Draw(surface)
    pen.text((42,27),'MMOBPG    /    PVP',font=font(23,'Black'),fill='#edc681')
    pen.text((40,54),'Duel in First City',font=font(48,'Heavy'),fill='#f8f6f1')
    pen.text((1880,38),'SIMULATED NETWORK    /    TCP' if impaired else 'DIRECT    /    TCP',font=font(21,'Black'),fill='#84cdda',anchor='ra')
    pen.text((1880,73),'110 / 220 ms RTT   ·   Jitter   ·   6% retransmission probability' if impaired else 'Local loopback',
             font=font(26,'Regular'),fill='#dae3f1',anchor='ra')
    for i, view in enumerate(views):
        x = 40+620*i
        color = ['#cca6ff','#80e6b3','#9ed2ff'][i]
        pen.rectangle([x,136,x+599,859],fill='#182131')
        pen.rectangle([x,136,x+599,139],fill=color)
        pen.text((x+19,150),view.name,font=font(32,'Heavy'),fill=color)
        pen.text((x+580,157),['T6 sword   /   Round shield','T2 sword   /   Tower shield','Game audio'][i],
                 font=font(22,'Regular'),fill='#e8edf5',anchor='ra')
    return surface


def tick(canvas, views, time, start, duration):
    pen = ImageDraw.Draw(canvas)
    marks = np.min([v.hits for v in views], axis=0)
    for i,v in enumerate(views):
        x = 40+i*620
        hit = np.searchsorted(v.hits,time,side='right')-1
        if hit < 0:
            pen.text((x+18,810),'Ready',font=font(25),fill='#b2bfd2')
            continue
        color = '#ffdb91' if time-v.hits[hit]<.5 else '#f0f3f8'
        pen.text((x+18,810),f'{hit+1:02d}    {LABELS[hit]}',font=font(25),fill=color)
        pen.text((x+582,810),f'{v.damage[hit]} damage    /    +{round((v.hits[hit]-marks[hit])*1000)} ms',
                 font=font(24,'Regular'),fill=color,anchor='ra')
    def axis(t):
        return 42+round(1836*(t-start)/duration)
    pen.rectangle((42,914,1878,917),fill='#39465b')
    pen.rectangle((42,914,axis(time),917),fill='#eec781')
    for j, when in enumerate(marks):
        x = axis(when)
        color = '#ffdb91' if time>=when else '#a7b5ca'
        pen.ellipse((x-8,907,x+8,923),fill=color)
        pen.text((x,937),LABELS[j],font=font(23),fill=color,anchor='ma')
    pen.text((42,1010),'Offsets show time since the first client registered each hit.',
             font=font(24,'Regular'),fill='#b2bfd2')
    pen.text((1878,1010),'LIVE CAPTURE    /    SPECTATOR AUDIO',font=font(21,'Black'),fill='#9ed2ff',anchor='ra')


def encode(folder):
    logs = sorted(folder.glob('client?.log'))
    assert len(logs)==3
    impaired = (folder/"link.log").exists()
    compare(logs, impaired)
    views = [View(folder,i) for i in range(3)]
    start = min(v.hits[0] for v in views)-3.85
    end = max(v.hits[-1] for v in views)+1.4
    n = round((end-start)*FPS)
    duration = n/FPS
    print('Contact times (s)', np.round([v.hits-start for v in views],3))
    out = folder/'videos'
    out.mkdir(exist_ok=True)
    layout = board(views, impaired)
    encoders = []
    try:
        for i,v in enumerate(views+[views[2]]):
            size = v.size if i<3 else layout.size
            path = out/((v.name if i<3 else 'Duel')+'.mp4')
            audio = v.soundtrack(start,duration) if i<3 else v.path/'trim.f32'
            cmd = [FFMPEG,'-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
                   '-s','%dx%d'%size,'-r',str(FPS),'-i','pipe:0','-f','f32le','-ar','48000',
                   '-ac','2','-i',str(audio),'-c:v','libx264','-threads','3','-preset','veryfast',
                   '-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(path)]
            encoders.append(subprocess.Popen(cmd,stdin=subprocess.PIPE))
        for t in start+np.arange(n)/FPS:
            canvas = layout.copy()
            for i,v in enumerate(views):
                j = np.searchsorted(v.times,t,side='right')-1
                assert 0<=j<len(v.times)-1
                with v.frame(j) as im:
                    encoders[i].stdin.write(im.tobytes())
                    w,h = im.size
                    r = round(.36*h)
                    clip = im.crop((w//2-r,h//2-r,w//2+r,h//2+r))
                    canvas.paste(clip.resize((600,600),Image.Resampling.LANCZOS),(40+i*620,198))
            tick(canvas,views,t,start,duration)
            encoders[3].stdin.write(canvas.tobytes())
    finally:
        for encoder in encoders:
            encoder.stdin.close()
        results = [encoder.wait() for encoder in encoders]
        assert not any(results),results
    print(out)


if __name__ == '__main__':
    encode(Path(sys.argv[1]))
