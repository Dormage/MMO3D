const {fs,sharp,out}=require('./pixel'),Zip=require('jszip')
async function ora(name,base,stack){
 let zip=new Zip(),{width:w,height:h}=await sharp(base).metadata()
 zip.file('mimetype','image/openraster',{compression:'STORE'})
 let xml='<image w="'+w+'" h="'+h+'" version="0.0.3" name="'+name+'"><stack>'
 for(let [i,[k,f]] of stack.reverse().entries()){
 let path='data/'+i+'.png'
 zip.file(path,fs.readFileSync(f))
 xml+='<layer name="'+k+'" src="'+path+'" x="0" y="0" opacity="1.0" visibility="visible" composite-op="svg:src-over"/>'
 }
 zip.file('stack.xml',xml+'</stack></image>')
 zip.file('mergedimage.png',fs.readFileSync(base))
 zip.file('Thumbnails/thumbnail.png',await sharp(base).resize(256,256,{fit:'inside'}).png().toBuffer())
 fs.writeFileSync(name+'.ora',await zip.generateAsync({type:'nodebuffer'}))
}
async function main(){
 let parts=[]
 for(let [name,l,t,w,h] of [['Hero',0,0,1024,728],['Boots',0,728,694,296],['Companion',694,728,330,296]]){
 let path='layers/'+name+'.png'
 await sharp(out+'duo-back.png').extract({left:l,top:t,width:w,height:h}).extend({left:l,top:t,right:1024-l-w,bottom:1024-t-h,background:'#00000000'}).toFile(path)
 parts.push([name,path])
 }
 await ora('duo',out+'duo-back.png',parts)
 await ora('logo',out+'logo-full.png',['plate','blade','letters'].map(k=>[k,'layers/'+k+'.png']))
 await ora('hero',out+'hero-flat.png',[...fs.readdirSync(out).filter(f=>/^hero-\d/.test(f)).sort().map(f=>[f.slice(7,-4),out+f]),['Adventurer and companion','layers/duo.png']])
 for(let mode of ['idle','win','tinker','run'])await ora('bot-'+mode,out+'bot-'+mode+'.png',fs.readdirSync('layers').filter(f=>f.startsWith(mode)).sort().map((f,i)=>[['Limbs','Body','Details'][i],'layers/'+f]))
}
main()
