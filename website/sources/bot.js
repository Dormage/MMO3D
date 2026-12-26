const {canvas,ink,slate:s,gold:g,violet:v}=require('./pixel')
function bot(mode,i=0){
 let run=mode=='run',win=mode=='win',fix=mode=='tinker',sleep=mode=='sleep'
 let a=canvas(64),b=canvas(64),c=canvas(64),z=canvas(64)
 let phase=i*Math.PI/4,x=run?34:32,y=sleep?43:win?26:fix?36:run?30-Math.round(Math.cos(phase*2)*2):32
 function disc(o,x,y,r,t=g){
 o.oval(x,y,r,r,ink);o.oval(x,y,r-1,r-1,t[1]);o.oval(x,y-1,r-1,r-2,t[3]);o.line(x-1,y-r+1,x+1,y-r+1,t[5]);if(r>=4)o.oval(x,y,Math.round(r*.52),Math.round(r*.52),t[2])
 }
 function rod(o,x,y,r,b,n){for(let j=n;j>=0;j--)for(let h=-j;h<=j;h++)for(let m=-j;m<=j;m++)o.line(x+h,y+m,r+h,b+m,[g[4],g[2],s[2],ink][j])}
 for(let k of [-1,1]){
 let t=phase+(k==1?0:Math.PI),h=x+k*6,f=run?Math.round(30+Math.cos(t)*14):h+2*k,l=run?53-Math.round(7*Math.max(0,Math.sin(t))):win?48:54
 if(!sleep){rod(a,h,y+10,f,l,3);disc(a,h,y+11,4,s);disc(a,f,l,4,s);a.rect(f-4,l,f+6,l+4,ink);a.rect(f-3,l,f+5,l+2,g[2]);a.line(f+2,l,f+4,l,g[4])}
 let hand=win?[x+k*24,y-12]:sleep?[x+k*16,51]:fix?[x+6+k*7,y+11]:run?[x+k*15-Math.round(7*Math.cos(t)),y+7+Math.round(4*Math.sin(t))]:[x+20*k,y+10]
 rod(a,x+12*k,y+2,...hand,3)
 disc(a,x+13*k,y+2,5)
 disc(fix?c:a,...hand,5,s)
 }
 let q=run?x-9:x
 rod(b,x-3,y-11,q,y-20,2)
 for(let j of [-1,1]){let m=q+j*(run?3+Math.round(Math.cos(phase)):4);disc(b,m,y-21,5);b.oval(m,y-21,2,2,null)}
 b.oval(x,y,16,15,ink);b.oval(x,y,15,14,g[1]);b.oval(x,y-1,15,13,g[2]);b.oval(x-1,y-3,14,11,g[3]);b.oval(x-2,y-5,12,8,g[4]);b.oval(x-3,y-6,9,6,g[3])
 let u=x+(run?4:1);b.oval(u,y+2,13,10,ink);b.oval(u,y+2,12,9,s[3]);b.oval(u,y+3,12,8,s[1]);b.oval(u,y+3,10,7,ink)
 for(let k of [-1,1]){
 let m=u+5*k
 if(win){b.line(m-2,y+4,m,y+1,g[4]);b.line(m,y+1,m+2,y+4,g[4])}
 else if(sleep)b.line(m-2,y+4,m+2,y+4,s[4])
 else{b.oval(m,y+3,2,3,v[2]);b.oval(m,y+2,1,2,v[4]);b.dot(m,y+1,v[5])}
 }
 b.line(x-10,y-8,x-6,y-11,g[5]);b.gem(u,y-8,6)
 disc(b,x-14,y,5);disc(b,x-14,y,3,s);b.dot(x-14,y,g[4])
 if(fix){for(let k=0;k<8;k++)rod(c,x+6,y+11,x+6+Math.round(6*Math.cos(k*.785)),y+11+Math.round(6*Math.sin(k*.785)),1);disc(c,x+6,y+11,6);disc(c,x+6,y+11,3,s)}
 if(win)for(let [x,y] of [[15,10],[51,6],[9,27],[56,30],[48,40],[19,4]]){c.line(x-2,y,x+2,y,g[4]);c.line(x,y-3,x,y+3,g[4]);c.dot(x,y,g[5])}
 for(let [j,m] of [a,b,c].entries()){z.paste(m);if(i==0&&(!j||j<2||fix||win))m.save('./layers/'+mode+j,16)}
 return z
}
for(let mode of ['idle','tinker','win','run'])bot(mode).save('bot-'+mode,16)
let sheet=canvas(512,64);for(let i=0;i<8;i++)sheet.paste(bot('run',i),i*64,0);sheet.save('bot-run-sheet',4)
let z=canvas(200,100)
for(let i=0;i<45;i++){let x=26+i*3,y=76+Math.round(Math.sin(i*.68)*2);z.oval(x,y,7,3,s[0]);z.line(x-2,y-1,x+2,y-2,s[2])}
for(let [x,y] of [[23,69],[157,72],[171,69],[38,70],[91,70]]){
 for(let k=-2;k<=2;k++){z.line(x,y+5,x+3*k,y-Math.abs(3-k*k),s[3]);z.dot(x+3*k,y-Math.abs(3-k*k),v[3])}}
z.paste(bot('sleep'),39,17)
for(let j=0;j<12;j++){let t=j*Math.PI/6,x=Math.round(125+24*Math.cos(t)),y=Math.round(69+6*Math.sin(t));z.oval(x,y,5,4,s[1]);z.oval(x-1,y-2,4,2,s[3]);z.line(x-3,y-3,x,y-4,s[4])}
for(let k of [-1,1]){let x=125+16*k;for(let j=0;j<7;j++)z.line(x,67-j,125-14*k,73-j,j<3?ink:'583a39');z.oval(x,64,3,4,g[1]);z.oval(x,64,2,2,g[2])}
for(let j=0;j<24;j++)z.dot(119+(j*13%17),60-j,s[j%3+1])
for(let [x,y] of [[43,37],[98,22],[171,38],[153,49],[33,52],[113,32]]){z.line(x-1,y,x+1,y,g[4]);z.line(x,y-2,x,y+2,g[4]);z.dot(x,y,g[5])}
z.save('board-offline',6)
