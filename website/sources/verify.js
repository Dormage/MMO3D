const {fs,sharp,out}=require('./pixel'),assert=require('assert'),zip=require('jszip')
async function run(){
let checked=0
for(let f of fs.readdirSync(out).filter(f=>f.endsWith('.png'))){
 let im=sharp(out+f),m=await im.metadata(),[w,h]=[m.width,m.height]
 let sizes=[[/^hero-mobile|climb-mobile/,1440,2560],[/^hero-/,3840,2160],[/^logo-(full|plain)/,2400,1120],[/^app-icon-16/,16],[/^app-icon-32/,32],[/^bot-run-sheet/,2048,256],[/^(logo-mark|duo|bot|app-icon)/,1024],[/^(marker|button|frame)/,192],[/^rank/,256],[/^edge/,3840,320],[/^divider/,1200,48],[/^board/,1200,600],[/^film-thumbnail/,1280,720],[/^(screen|film-)/,1920,1080],[/^climb/,3840,1440],[/^world/,3200,2000],[/^share/,1200,630],[/^social-square/,1080],[/^social-story/,1080,1920]]
 let [,x,y]=sizes.find(([r])=>r.test(f))
 assert(w==x&&h==(y||x)&&m.space=='srgb',f)
 let rgba=await im.ensureAlpha().raw().toBuffer(),alpha=0,solid=0
 for(let j=3;j<rgba.length;j+=4){if(rgba[j]==0)alpha++;if(rgba[j]==255)solid++}
 assert(solid>0,f)
 if(/^(hero-[2-6]|logo-|duo|bot|frame|button|divider|edge|rank|board|marker)/.test(f))assert(alpha>0,f)
 else assert(solid==w*h,f)
 if(/^edge-/.test(f))for(let j=0;j<h;j++){let i=j*w*4,k=i+w*4;assert(rgba.subarray(i,i+4).equals(rgba.subarray(k-4,k)),f)}
 checked++
}
console.log(checked,'PNGs decoded with expected sizes, color space and transparency')
for(let file of fs.readdirSync('.').filter(f=>f.endsWith('.ora'))){
 let obj=await zip.loadAsync(fs.readFileSync(file),{checkCRC32:true})
 let xml=await obj.file('stack.xml').async('text')
 let files=[...xml.matchAll(/src="(.*?)"/g)].map(m=>m[1]).reverse()
 let images=await Promise.all(files.map(async f=>({input:await obj.file(f).async('nodebuffer')})))
 let merged=sharp(await obj.file('mergedimage.png').async('nodebuffer'))
 let {width,height}=await merged.metadata()
 let base=sharp({create:{width,height,channels:4,background:'#00000000'}})
 let a=await merged.ensureAlpha().raw().toBuffer(),b=await base.composite(images).raw().toBuffer()
 let err=0;for(let i=0;i<a.length;i++)err=Math.max(err,Math.abs(a[i]-b[i]))
 console.log(file,files.length,'layers, max diff',err);assert(err<=1)
}
let map=require('../assets/world-map.json')
assert(map.nodes.length===10&&map.links.length===12)
for(let n of map.nodes)assert(fs.existsSync(out+n.marker))
assert(fs.statSync(out+'film-loop.mp4').size<8000000&&fs.statSync(out+'film-thumbnail.png').size<2000000)
}
run()
