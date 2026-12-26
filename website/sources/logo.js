const {canvas,ink,slate:s,gold:g,violet:v}=require('./pixel')
function sword(z,x,y,t=1){
 const co=(a,b)=>[Math.round(x+a*t),Math.round(y+b*t)]
 const poly=(a,c)=>z.poly(a.flatMap(([i,j])=>co(i,j)),c)
 for(let m of [-1,1])for(let i=3;i>=0;i--){
  let a=m*(31-4*i),b=-9+6*i
  poly([[m*4,2],[a-m*7,b+5],[a,b],[a-m*3,b+8],[a-m*7,b+11],[m*6,10]],ink)
  poly([[m*5,3],[a-m*7,b+6],[a-m*2,b+3],[a-m*4,b+7],[a-m*8,b+10],[m*5,9]],g[2])
  poly([[m*5,4],[a-m*7,b+6],[a-m*2,b+3],[a-m*8,b+8]],g[4])
 }
 poly([[-5,1],[5,1],[5,24],[0,34],[-5,24]],ink)
 poly([[-4,1],[4,1],[4,24],[0,31],[-4,24]],s[4])
 poly([[-3,1],[0,1],[0,30],[-3,24]],'fffae5')
 poly([[1,4],[3,4],[3,24],[1,27]],s[3])
 z.rect(...co(-3,-13),...co(3,1),ink)
 z.rect(...co(-2,-12),...co(2,0),g[1])
 for(let i=-11;i<0;i+=3)z.line(...co(-2,i),...co(2,i-1),g[3])
 z.gem(...co(0,-13),Math.max(3,Math.round(4*t)),g)
 z.rect(...co(-12,-2),...co(12,2),ink)
 z.rect(...co(-11,-1),...co(11,1),g[2])
 z.line(...co(-11,-1),...co(11,-1),g[4])
 z.gem(...co(0,1),Math.max(3,Math.round(8*t)))
}
let plate=canvas(240,112),blade=canvas(240,112),mask=canvas(240,112),letters=canvas(240,112);
for(let [n,c] of [[0,ink],[2,s[3]],[3,s[5]],[4,s[2]],[6,ink],[7,s[1]]]){
 let a=[[1+n,30+n],[42,30+n],[49,24+n],[191,24+n],[198,30+n],[238-n,30+n],[228-n,43+n],[228-n,75],[235-n,96-n],[206-n,87-n],[140,87-n],[134,94-n],[106,94-n],[100,87-n],[34+n,87-n],[4+n,96-n],[11+n,75],[11+n,43+n]]
 plate.poly(a.flat(),c)
}
for(let x=14;x<230;x+=10)plate.line(x,38,x+3,35,s[2])
for(let x of [21,44,74,166,196,219])plate.gem(x, x==21||x==219?84:83,2,s)
sword(blade,120,21,1.22)
blade.rect(100,36,140,68,null)
blade.poly([112,68,128,68,128,95,120,110,112,95],ink)
blade.poly([114,68,126,68,126,95,120,106,114,95],s[4])
blade.poly([115,68,120,68,120,104,115,95],'fffae5')
blade.poly([121,78,125,78,125,95,121,102],s[3])
function letter(x,k){
 let p=(a,c='ffffff')=>mask.poly(a.map((n,i)=>n+(i%2?39:x)),c),stem=()=>p([0,0,13,0,10,3,10,32,14,35,0,35,3,32,3,3])
 if(k=='M')p([0,0,12,0,20,17,28,0,39,0,36,3,36,32,39,35,26,35,29,32,29,11,19,32,9,11,9,33,13,35,0,x==14?43:35,3,32,3,3])
 if(k=='O'||k=='G'){mask.oval(x+15,56,15,18,'ffffff');mask.oval(x+15,56,8,13,null)}
 if(k=='G'){mask.rect(x+16,45,x+31,60,null);p([16,17,32,17,29,20,29,36,32,42,22,37,22,22,16,22]);p([18,0,30,0,27,9,20,5])}
 if(k=='B'||k=='P'){stem();for(let j of k=='B'?[0,16]:[0]){
 let b=j?35:k=='P'?21:19
 p([7,j,22,j,27,j+3,29,j+7,29,b-6,26,b-2,22,b,7,b])
 p([11,j+5,19,j+5,22,j+7,22,b-7,19,b-4,11,b-4],null)
 }}
}
for(let [x,c] of [[14,'M'],[56,'M'],[98,'O'],[131,'B'],[164,'P'],[193,'G']])letter(x,c)
for(let y=35;y<87;y++)for(let x=0;x<240;x++)if(mask.get(x,y)){
let i=!mask.get(x,y-1)?5:!mask.get(x,y+1)?1:!mask.get(x-1,y)?4:!mask.get(x+1,y)?2:y<45?4:y>68?2:y>59&&(x*7+y*13)%11<2?2:3
mask.dot(x,y,g[i])}
letters.paste(mask,0,3,ink);letters.stroke(mask,2);letters.paste(mask,0,1,g[1]);letters.paste(mask)
let full=canvas(240,112),plain=canvas(240,112)
for(let [k,z] of Object.entries({plate,blade,letters})){z.save('./layers/'+k,10);full.paste(z);if(k!='plate')plain.paste(z)}
full.save('logo-full',10);plain.save('logo-plain',10)
let mark=canvas(64);sword(mark,32,22,1.03);mark.save('logo-mark',16)
let mono=canvas(240,112);mono.paste(blade);mono.rect(0,35,239,78,null);mono.paste(mask);mono.svg('logo-mono')
for(let y=18;y<29;y++)for(let x=27;x<=37;x++)if(Math.abs(x-32)+Math.abs(y-23)==5)mark.dot(x,y,null)
mark.svg('mark-mono')
for(let n of [64,32,16]){
 let z=canvas(n);for(let y=0;y<n;y++)for(let x=0;x<n;x++)z.dot(x,y,s[Math.hypot(x-n/2,y-n/2)>n*.46?0:1])
 if(n>16)sword(z,n/2,n==64?22:11,n==64?1:.5)
 else {z.rect(7,2,8,13,s[4]);z.line(7,5,7,14,'fffdee');for(let m of [-1,1])for(let j=0;j<3;j++){let x=m==1?15:0;z.line(x-m*j,3+j*2,x-m*5,5+j,g[4-j]);z.line(x-m*j,4+j*2,x-m*5,6+j,g[2])}z.gem(8,6,3);z.dot(8,6,v[3]);z.rect(7,1,8,2,g[4])}
 z.save('app-icon-'+(n==64?1024:n),n==64?16:1)
}
