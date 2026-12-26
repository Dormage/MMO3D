const {canvas,ink,slate:s,gold:g,violet:v}=require('./pixel')
for(let [n,k] of ['frame-panel','frame-card','button-normal','button-hover','button-pressed'].entries()){
 let z=canvas(48),btn=n>1,hot=n==3,down=n==4,glint=hot?g[5]:n==1?s[5]:g[4],lit=hot?g[4]:n==1?s[4]:g[3]
 let bands=[ink,s[2],ink,lit,g[1],ink,s[3],s[2],s[1]]
 if(btn)bands=[ink,s[3],ink,lit,g[1],ink,down?s[0]:hot?v[4]:s[4],down?s[1]:hot?v[3]:s[3]]
 for(let j=0;j<48;j++)for(let i=0;i<48;i++){
  let a=Math.min(i,47-i),b=Math.min(j,47-j),d=Math.min(a,b,Math.floor((a+b-5)*.7))
  if(d<0)continue;
  let c=bands[d]
  if(!c&&btn)c=hot?(j<13?'8950c2':j>34?'532481':'7235a4'):down?(j<13?s[0]:'332044'):(j<13?'594876':j>34?'302442':'44325c')
  if(j<5&&d==3)c=glint
  if(j>=41&&d==6)c=ink
  if(d==7&&j>=40)c=hot?v[1]:s[1]
  if(c)z.dot(i,j,c)
 }
 for(let i of [1,-1])for(let j of [1,-1]){
  let x=i==1?7:40,y=j==1?7:40
  for(let m of [1,2,3]){z.line(x+i*m,y,x+7*i,y-(m-1)*j,m==1?ink:lit);z.line(x,y+j*m,x-(m-1)*i,y+7*j,m==1?ink:lit)}
  z.gem(x,y,n==1?4:6,down?s:v)
  if(hot){z.line(x-3,y,x+3,y,v[4]);z.line(x,y-3,x,y+3,v[4]);z.dot(x,y,'ffffff')}
 }
 z.save(k,4)
}
let z=canvas(300,12);z.rect(0,4,299,8,ink);z.rect(0,5,299,6,g[2]);z.rect(0,5,299,5,g[4])
for(let i=30;i<300;i+=60){z.gem(i-8,6,3,g);z.gem(i+8,6,3,g);z.gem(i,6,5)}
z.save('divider',4)
for(let [j,m] of [g,['23203e','394064','65869f','96bad2','d7eafa','ffffff'],['3d1926','732e23','a65234','d27b4f','f5ad74','ffd9ab']].entries()){
 let z=canvas(64)
 for(let sign of [1,-1]){
 let p=(a,c)=>z.poly(a.map((x,i)=>i%2?x:31+sign*x),c)
 for(let i=2;i>=0;i--){
 let x=30-i*3,y=10+i*10+j*3
 p([10,y+6,x,y,x-3,y+10,9,y+16],ink);p([10,y+7,x-2,y+2,x-4,y+9,9,y+13],m[2]);p([10,y+7,x-2,y+2,x-5,y+6,10,y+10],m[4])
 }
 p([2,35,16,34,24,57,15,54,10,61],ink);p([4,36,15,36,22,55,14,51,10,58],v[1])
 }
 for(let [k,c] of [ink,m[2],m[4],m[3],ink,s[2],s[1]].entries())z.poly([31,5+k,50-k,14+k,48-k,37,42-k,45,31,53-k,20+k,45,14+k,37,12+k,14+k],c)
 for(let i=0;i<=j;i++){let x=31+(i-j/2)*6;z.rect(x-1,24,x+1,36,m[3]);z.line(x-1,24,x-1,35,m[5]);z.line(x-2,23,x+2,23,m[4]);z.line(x-2,37,x+2,37,m[2])}
 z.gem(31,13,6);z.gem(31,45,3,m)
 if(!j){z.poly([17,4,26,10,31,1,37,10,46,4,41,15,21,15],g[1]);z.poly([19,6,26,12,31,3,37,12,44,6,40,13,22,13],g[4]);z.gem(31,13,6)}
 z.save('rank-'+(j+1),4)
}
