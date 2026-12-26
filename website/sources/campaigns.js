const {sharp,fs,out}=require('./pixel')
const {compose,png}=require('./scene')
async function campaigns(){
 let logo=out+'logo-full.png',sky='originals/sky.png'
 let share=await compose(600,315,[['./layers/flat.png',0,0,600,315],[logo,145,6,310,145]])
 await png(share,2,'share')
 let end=await compose(960,540,[[sky,0,0,960,540],[logo,240,64,480,224]])
 await png(end,2,'film-end')
 for(let [name,w,h,foot,k] of [['social-square',540,540,112,2],['social-story',540,960,186,2],['screen',960,540,98,2],['print',716,1007,204,5]]){
 let top=h-foot,wide=w==960,lg=wide?394:h==540?318:w==540?420:530
 let src=wide?'./layers/flat.png':h==540?'./layers/flat.png':'./layers/mobile.png'
 let left=[0,0,.5,1],right=[.5,0,.5,1]
 let tall=h>540
 let sw=wide?1:w/540,sh=wide?1:top/780
 let parts=wide?[[src,0,0,w,472]]:tall?[
 [sky,0,0,540,625],['islands',36,244,204,229,left],['islands',294,240,235,255,right],
 ['castle',0,298,220,375,left],['castle',310,300,230,371,right],['town',-35,398,610,382],
 ['golems',0,469,220,311,left],['golems',285,478,255,302,right],['cliff',-60,524,456,341],['duo',138,498,248,248]
 ].map(([f,x,y,a,b,r])=>[f,Math.round(x*sw),Math.round(y*sh),Math.round(a*sw),Math.round(b*sh),r]):[
 [sky,0,0,540,380],['castle',0,58,224,288,left],['castle',303,65,237,281,right],['town',0,174,540,254],['golems',0,219,224,209,left],['golems',310,201,230,227,right],['cliff',-29,237,375,255],['duo',146,245,159,159]
 ]
 let img=await compose(w,top,[...parts,[logo,(w-lg)/2,Math.round(h*.03),lg,Math.round(lg*112/240)]])
 let sep=await sharp(out+'divider.png').resize(w,Math.round(w*.04),{kernel:'nearest'}).png().toBuffer()
 let buf=await sharp({create:{width:w,height:h,channels:3,background:'#131123'}}).composite([{input:img,left:0,top:0},{input:sep,left:0,top:top-Math.round(w*.02)}]).png().toBuffer()
 buf=await sharp(buf).flatten({background:'#131123'}).png().toBuffer()
 if(name=='print')await sharp(buf).resize(3580,5035,{kernel:'nearest'}).extract({left:0,top:1,width:3579,height:5032}).png().toFile('layers/a3.png')
 else await png(buf,k,name)
 }
}
campaigns()
