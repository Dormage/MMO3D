from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

root = Path('/home/dormage/code/MMO3D2/art/black_dragon/review')
clips = {
    'Idle': ('side', [0, 30, 60, 90]),
    'Walk': ('side', [0, 10, 20, 30, 40, 50]),
    'Fly': ('hero', [0, 8, 16, 24, 32, 40]),
    'Attack': ('hero', [0, 8, 16, 24, 32, 40, 48, 56]),
    'Breath': ('hero', [0, 15, 25, 35, 45, 60, 75, 85]),
    'Roar': ('hero', [0, 8, 16, 24, 40, 56, 68]),
    'Hit': ('hero', [0, 3, 6, 10, 14]),
    'Death': ('side', [0, 10, 20, 30, 45, 60, 80, 100, 120]),
}
try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 25)
    small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 18)
    titlefont = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 34)
except Exception:
    font = small = titlefont = ImageFont.load_default()

for clip, (view, frames) in clips.items():
    imgs = []
    for f in frames:
        p = root / ('%s_%03d.jpg' % (clip, f))
        if p.exists():
            imgs.append((f, Image.open(p).convert('RGB')))
    if not imgs:
        continue
    w, h = imgs[0][1].size
    cols = 2 if len(imgs) <= 4 else 3
    rows = (len(imgs) + cols - 1) // cols
    pad = 12
    cap = 34
    head = 58
    sheet = Image.new('RGB', (cols * w + (cols + 1) * pad, head + rows * (h + cap) + pad), (12, 10, 20))
    d = ImageDraw.Draw(sheet)
    d.text((pad + 4, 12), 'Black Dragon  /  %s  (%s view)' % (clip, view), fill=(228, 220, 255), font=titlefont)
    for i, (f, im) in enumerate(imgs):
        col, row = i % cols, i // cols
        x = pad + col * (w + pad)
        y = head + row * (h + cap)
        sheet.paste(im, (x, y))
        d.text((x + 6, y + h + 5), 'frame %d' % f, fill=(180, 168, 220), font=small)
    sheet.save(root / ('sheet_%s.jpg' % clip), quality=90)
    print('@@SHEET', clip, sheet.size)
