const {canvas,slate:s,gold:g,ink,violet:v}=require('./pixel')
let seed=412
function rand(n){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return Math.floor(seed*n/4294967296)}
for(let [n,name] of ['graveyard','forest','desert'].entries()){
 let z=canvas(480,40),p=[['191729','332d48','534864','827290','b398a7'],['132535','214041','337152','6a9c45','bad05b'],['411f36','803b32','ba5c32','e48b42','ffd581']][n]
 function horizon(x){return 25+Math.round(2*Math.sin(x*Math.PI/40)+2*Math.sin(x*Math.PI/15))}
 for(let i=0;i<480;i++){
 let h=horizon(i)
 for(let y=h;y<40;y++){let d=y-h;z.dot(i,y,p[d==0?4:d<3?3:d<5+rand(3)?2:d<9+rand(5)?1:0])}
 if(rand(4)==0)z.line(i,h,i,h-rand(4),p[3])
 }
 for(let x=14;x<470;x+=12+rand(17)){
 let y=horizon(x),h=10+rand(11)
 if(n==1){
 z.rect(x-1,y-h,x+1,y,p[0])
 for(let i=2;i>=0;i--){let j=y-h+i*4,k=4+i*2;z.poly([x,j-4,x-k,j+5,x-2,j+4,x,j+6,x+k,j+5],p[0]);z.poly([x,j-4,x-k,j+3,x,j+2,x+k,j+3],p[1]);z.poly([x,j-4,x-k+1,j+2,x-1,j],p[2]);z.line(x,j-4,x-2,j-1,p[3])}
 }else if(!n){
 if(rand(3)){z.rect(x-2,y-h+3,x+2,y,p[1]);z.rect(x-6,y-h+6,x+6,y-h+9,p[1]);z.line(x-2,y-h+4,x-2,y-2,p[3]);z.line(x-6,y-h+6,x+6,y-h+6,p[4]);z.line(x-2,y-h+3,x+2,y-h+3,p[4]);z.dot(x,y-h+8,v[3])}
 else{z.oval(x,y-8,5,5,p[3]);z.rect(x-5,y-8,x+5,y,p[3]);z.rect(x-4,y-8,x+4,y,p[1]);z.oval(x,y-7,4,4,p[1]);z.line(x-2,y-6,x+2,y-6,p[2]);z.line(x,y-8,x,y-3,p[2])}
 z.rect(x-7,y-1,x+7,y+1,p[1])
 }else if(rand(2)){z.rect(x-2,y-h,x+2,y,p[1]);z.line(x-1,y-h,x-1,y-2,p[3]);for(let a of [-1,1]){let t=y-7+a*2;z.rect(x-6,t,x+5,t+2,p[1]);z.rect(x+6*a-1,t-6,x+6*a+1,t+1,p[1]);z.dot(x+6*a,t-7,g[4])}}
 else{z.poly([x-9,y,x-5,y-h+5,x+4,y-h+5,x+9,y],p[1]);z.poly([x-8,y,x-5,y-h+5,x+1,y-h+5,x-2,y],p[2]);z.line(x-5,y-h+5,x+4,y-h+5,p[4])}
 }
 for(let i=0;i<130;i++){let x=2+rand(476),y=horizon(x)+rand(10);z.line(x-1,y,x+1,y,p[rand(3)]);if(rand(4)==1)z.dot(x,y-4,n==2?g[4]:v[3])}
 for(let i=0;i<40;i++)z.dot(479,i,z.get(0,i)?z.d.toString('hex',4*480*i,4*480*i+3):null)
 z.save('edge-'+name,8)
}
