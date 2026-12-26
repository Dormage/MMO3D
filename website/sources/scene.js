const {sharp,fs,out}=require('./pixel')
const clear=(w,h)=>sharp({create:{width:w,height:h,channels:4,background:'#00000000'}})
async function png(buf,k,f){
 const {data,info:{width,height}}=await sharp(buf).ensureAlpha().raw().toBuffer({resolveWithObject:true})
 const stride=width*k*4, dest=Buffer.alloc(stride*height*k)
 for(let y=0;y<height;y++){
  let start=stride*y*k
  for(let x=0;x<width;x++){
   let c=data.readUInt32BE((width*y+x)*4)
   for(let j=0;j<k;j++)dest.writeUInt32BE(c,start+(x*k+j)*4)
  }
  for(let j=1;j<k;j++)dest.copy(dest,start+j*stride,start,start+stride)
 }
 await sharp(dest,{raw:{width:width*k,height:height*k,channels:4}}).png().toFile(out+f+'.png')
}
async function place(file,x,y,w,h,box,W,H){
 let im=sharp(file.includes('/')?file:'originals/'+file+'.png')
 if(box){let {width,height}=await im.metadata(),[i,j,k,l]=box;im=im.extract({left:Math.floor(i*width),top:Math.floor(j*height),width:Math.floor(k*width),height:Math.floor(l*height)})}
 im=im.resize(w,h,{fit:'fill'})
 if(x<0||y<0||x+w>W||y+h>H)im=im.extract({left:Math.max(-x,0),top:Math.max(-y,0),width:Math.min(x+w,W)-Math.max(x,0),height:Math.min(y+h,H)-Math.max(y,0)})
 return {input:await im.png().toBuffer(),left:Math.max(x,0),top:Math.max(y,0)}
}
async function compose(w,h,parts){
 return clear(w,h).composite(await Promise.all(parts.map(([f,x,y,a,b,r])=>place(f,x,y,a,b,r,w,h)))).png().toBuffer()
}
async function hero(mobile=false){
 let W=mobile?360:960,H=mobile?640:540
 let left=[0,0,.5,1],right=[.5,0,.5,1]
 let parts=mobile?[
 [['sky',0,0,360,485]],
 [['islands',28,145,135,150,left],['islands',192,94,170,192,right]],
 [['castle',0,215,146,238,left],['castle',208,197,152,259,right]],
 [['town',-31,317,424,323]],
 [['golems',0,410,154,230,left],['golems',195,403,165,237,right]],
 [['cliff',-56,438,326,282]],
 [['duo',86,449,161,161]]
 ]:[
 [['sky',0,0,960,540]],
 [['islands',150,43,261,288,left],['islands',584,5,320,350,right]],
 [['castle',0,49,417,375,left],['castle',539,69,421,355,right]],
 [['town',0,220,960,320]],
 [['golems',0,227,396,313,left],['golems',565,198,395,342,right]],
 [['cliff',-20,266,634,355]],
 [['duo',314,302,192,192]]
 ]
 let layers=[]
 for(let [i,group] of parts.entries()){
 let buf=await compose(W,H,group);layers.push({input:buf})
 if(!mobile)await png(buf,4,i==6?'../sources/layers/duo':'hero-'+(i+1)+'-'+group[0][0])
 }
 let scene=await clear(W,H).composite(layers).png().toBuffer()
 if(mobile)scene=await sharp(scene).flatten({background:'#193854'}).png().toBuffer()
 await sharp(scene).png().toFile('./layers/'+(mobile?'mobile':'flat')+'.png')
 await png(scene,4,mobile?'hero-mobile':'hero-flat')
}
async function main(){
 for(let [f,w,h,k] of [['climb',1920,720,2],['climb-mobile',720,1280,2],['duo',256,256,4]])await png(await sharp('originals/'+f+'.png').resize(w,h,{fit:'fill'}).png().toBuffer(),k,f=='duo'?'duo-back':f)
 await hero();await hero(true)
}
module.exports={compose,png,clear}
if(require.main===module)main()
