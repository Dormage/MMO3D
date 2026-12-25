#!/usr/bin/env python3
from PIL import Image, ImageDraw, ImageFont
import json,base64,io
sites=json.load(open('.path_audit/portal_survey/sites.json'))
charts=json.load(open('data/minimaps.json'))
DEBUG={'ruins2':(3.8,0),'sobioor':(30,27),'pines':(0,-3.8),'graveyard':(3.8,0),'town':(5.85,12.85),'desert':(5.25,2.75),'wetlands':(3.797,0.006),'island':(0,-3.8)}
FUTURE={('wetlands','E'),('graveyard','S')}
AMBER={('desert','W')}
layout=[['island','sobioor','desert'],['pines','ruins2','graveyard'],['town','wetlands','cave2']]
NAMES={'wetlands':'Living Wetlands','sobioor':'Sobioor','desert':'Ashkari Bazaar','pines':'Pines','ruins2':'Second City','graveyard':'Gy Graveyard','town':'First City','island':'Cave 1 / Flying Islands','cave2':'Cave 2'}
NOTE={('wetlands','E'):' future',('graveyard','S'):' future',('town','N'):' (outer trail)'}
P=480; GAP=14; HEAD=88; FOOT=112; W=GAP*4+P*3; H=HEAD+GAP+P*3+FOOT
sheet=Image.new('RGB',(W,H),(18,22,29)); d=ImageDraw.Draw(sheet)
try:
 font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
 fontb=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20)
 fonts=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',12)
 fontm=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',14)
except Exception:
 font=fontb=fonts=fontm=ImageFont.load_default()
d.text((GAP,14),'Road portal network',font=fontb,fill=(235,240,250))
d.text((GAP,44),'3x3 linked world · implemented green · new west gate/road amber · future grey · star = retained debug teleporter',font=font,fill=(180,195,215))
# column row labels
for ri,row in enumerate(layout):
 for ci,region in enumerate(row):
  x=GAP+ci*(P+GAP); y=HEAD+ri*(P+GAP)
  d.rectangle([x-1,y-1,x+P+1,y+P+1],outline=(55,70,95),width=1)
  if region=='cave2':
   d.rectangle([x,y,x+P,y+P],fill=(24,29,38))
   d.text((x+25,y+170),'CAVE 2',font=fontb,fill=(175,185,200))
   d.text((x+25,y+202),'map not authored',font=font,fill=(140,150,165))
   d.text((x+25,y+230),'north socket <- Graveyard S',font=fonts,fill=(130,140,155))
   d.text((x+25,y+250),'west socket <- Wetlands E',font=fonts,fill=(130,140,155))
   d.text((x+25,y+280),'reserve both road ends',font=fonts,fill=(130,140,155))
   continue
  c=charts[region]; im=Image.open(io.BytesIO(base64.b64decode(c['png']))).convert('RGB').resize((P,P))
  sheet.paste(im,(x,y)); step=c['step']*.001; ox=c['x']*step; oz=c['y']*step
  def pos(wx,wz): return (x+int((wx-ox)/step/ (im.width/(P*step)) ) if False else x+int((wx-ox)/step), y+int((wz-oz)/step))
  # above formula: chart image px = (wx-ox)/step; resized factor P / c.png width
  src_w=Image.open(io.BytesIO(base64.b64decode(c['png']))).width
  def pos(wx,wz): return (x+int(((wx-ox)/step)*P/src_w), y+int(((wz-oz)/step)*P/src_w))
  # markers
  for side,row2 in sites[region].items():
   wx,wz=row2['x'],row2['z']; px,py=pos(wx,wz)
   amber=(region,side) in AMBER; future=(region,side) in FUTURE
   color=(245,180,55) if amber else ((145,150,162) if future else (80,230,140))
   d.ellipse([px-7,py-7,px+7,py+7],fill=color,outline=(10,12,16),width=2)
   # label target above/below
   label=('-> '+NAMES.get(row2['target'],row2['target'])) + ('  new west gate/road' if amber else (NOTE.get((region,side),'') if not future else '  future'))
   # clamp label
   tw=d.textlength(label,font=fonts)
   lx=max(x+4,min(x+P-tw-4,px-10)); ly=py-22
   if ly<y+4: ly=py+10
   d.rectangle([lx-2,ly-1,lx+tw+2,ly+15],fill=(13,16,22))
   d.text((lx,ly),label,font=fonts,fill=color)
  # debug star
  if region in DEBUG:
   wx,wz=DEBUG[region]; px,py=pos(wx,wz)
   # draw star
   import math
   pts=[]
   for i in range(10):
    ang=-math.pi/2+i*math.pi/5; r=8 if i%2==0 else 3.5
    pts.append((px+r*math.cos(ang),py+r*math.sin(ang)))
   d.polygon(pts,fill=(255,255,255),outline=(10,12,16))
  # title plate
  d.rectangle([x,y+P-27,x+P,y+P],fill=(13,16,22))
  d.text((x+9,y+P-24),NAMES[region]+'  ['+region+']',font=fontm,fill=(225,232,245))
# legend/footer
y=HEAD+3*P+GAP*3-6
d.text((GAP,y+8),'All 20 existing sites use the live road-portal prefab; the west Bazaar now opens through a new arch and ramp to its portal pad.',font=fonts,fill=(180,195,215))
d.text((GAP,y+28),'Implemented: Bazaar west gate + 20 m road stub to (-72,0); First City north outer trail; road portal at 0.4x the lair ring.',font=fonts,fill=(245,180,55))
d.text((GAP,y+48),'World: NW Cave 1 = Flying Islands; S = Living Wetlands; SE = future Cave 2. Client+server nav rebaked. Tests: test_road_portals, test_bazaar_west_link.',font=fonts,fill=(145,155,170))
sheet.save('.path_audit/portal_survey/portal_plan_overview.png')
print(sheet.size)
