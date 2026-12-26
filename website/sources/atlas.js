const {canvas,fs,sharp,out,ink,slate:s,gold:g,violet:v}=require('./pixel')
const regions=require('../../data/regions.json').regions
const loc={town:[121,405],island:[89,65],pines:[107,220],wetlands:[342,397],sobioor:[352,87],desert:[546,98],graveyard:[538,222],ruins2:[324,247],cave2:[536,375],dragon_lair:[732,172]}
let map=canvas(800,500),links=[],nodes=[]
let accents=['f37d50','96e7f6','74cd71','41c7c7','e6e9ff','ffcf60','b18dd5','ffa264','d481ff','ff6547']
for(let [n,[id,pt]] of Object.entries(loc).entries()){
 let z=canvas(48),c=accents[n]
 z.poly([13,31,34,31,24,46],ink);z.poly([16,32,31,32,24,43],g[3])
 for(let [i,k] of [ink,g[2],g[4],ink,s[2],s[0]].entries())z.oval(24,20,19-i,19-i,k)
 z.line(17,4,22,3,g[5]);z.line(27,3,31,5,g[5])
 let p=(...a)=>z.poly(a,c)
 if(id=='town'){p(13,20,24,10,35,20);z.rect(17,21,31,29,c);z.rect(22,24,26,29,ink)}
 if(id=='pines'){for(let i=0;i<3;i++)p(24,9+i*5,18-i*2,16+i*5,30+i*2,16+i*5);z.rect(23,26,25,30,c)}
 if(id=='island'){p(13,18,34,18,23,29);z.rect(19,14,28,16,c);z.rect(22,11,25,16,c);z.line(17,18,17,25,c);z.line(30,18,30,27,c)}
 if(id=='graveyard'){z.rect(22,10,26,29,c);z.rect(16,15,32,18,c);z.rect(18,28,30,30,c)}
 if(id=='cave2'){p(20,16,24,9,28,16,24,30);p(14,17,19,20,21,28);p(34,17,29,20,27,28);z.line(24,12,24,23,v[5])}
 if(id=='ruins2'||id=='sobioor'){for(let x of id=='ruins2'?[15,22,29]:[20]){z.rect(x,14,x+4,28,c);z.rect(x-1,12,x+5,15,c);z.dot(x+2,18,ink);z.line(x+2,19,x+2,21,ink)}z.rect(17,25,31,28,c);if(id=='sobioor'){z.rect(22,9,23,14,c);z.rect(23,9,30,11,g[3])}}
 if(id=='desert'){z.oval(24,19,8,7,c);p(24,9,19,15,29,15);z.rect(15,21,33,22,ink);z.rect(16,23,32,28,c);z.rect(22,25,26,28,ink)}
 if(id=='wetlands'){for(let i=0;i<3;i++)for(let x=14;x<34;x++)z.rect(x,18+4*i+Math.round(Math.sin(x*.66)),x,19+4*i+Math.round(Math.sin(x*.66)),c);z.oval(24,12,3,3,g[4])}
 if(id=='dragon_lair'){p(14,10,23,16,29,10,28,16,33,13,30,21,34,26,27,27,24,24,19,29,20,19);z.rect(25,19,28,20,ink)}
 z.save('marker-'+id,4)
 nodes.push({id,name:regions.find(x=>x.id==id).name,x:pt[0]*4,y:pt[1]*4,marker:'marker-'+id+'.png'})
}
for(let {region:a,to:b,future} of Object.values(require('../../data/road_portals.json').portals)){
 if(future||a>b)continue
 links.push([a,b])
 let [x,y]=loc[a],[u,w]=loc[b],d=Math.hypot(u-x,w-y),l=Math.round(d/9)
 for(let j=0;j<=l;j++){let t=j/l,k=Math.sin(t*Math.PI*2)*9+Math.sin(t*3.14)*6,h=x+(u-x)*t+k*(w-y)/d,r=y+(w-y)*t-k*(u-x)/d;map.oval(h,r,3,3,ink);map.oval(h,r,2,2,g[3]);map.line(h-1,r-1,h+1,r-1,g[5])}
}
fs.writeFileSync(out+'world-map.json',JSON.stringify({width:3200,height:2000,anchor:[96,184],nodes,links},null,2))
async function atlas(){
 let img=await sharp('originals/map.png').resize(800,500).composite([{input:map.buf()}]).png().toBuffer()
 await sharp(img).resize(3200,2000,{kernel:'nearest'}).toFile(out+'world-map.png')
 fs.writeFileSync('layers/atlas.png',img)
}
atlas()
