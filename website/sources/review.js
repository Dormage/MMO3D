const {fs,sharp,out}=require('./pixel')
const sorted=fs.readdirSync(out).filter(f=>/\.(png|svg)$/.test(f))
const map=require('../assets/world-map.json')
const layers=sorted.filter(f=>/^hero-\d/.test(f))
const groups=[['Artwork',/^(climb|hero-(mobile|flat)|share)/],['Marks and icons',/^(logo|mark-|app-)/],['Companion and rankings',/^(duo|bot|board|rank)/],['Interface',/^(button|frame|divider|edge-)/],['Film and campus',/^(film|social|screen)/]]
let html=`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MMOBPG • Asset proof</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;background:#110e21;color:#eee6ff;max-width:1260px;padding:3vw;font:16px/1.5 system-ui}h1,h2{font-family:Georgia,serif;color:#ffdc79}a{color:inherit;text-decoration:none}a:hover{color:#ffdc79}.scene{position:relative;overflow:hidden;aspect-ratio:16/9;background:#426785}.scene img{position:absolute;width:100%;height:auto;inset:0}.scene .duo{width:20%;top:55.925926%;left:32.708333%}.scene .logo{width:36%;top:5%;left:32%}.atlas{aspect-ratio:8/5}.atlas a{display:block;position:absolute;width:6%;transform:translate(-50%,-95.833%);aspect-ratio:1}.atlas a:hover{filter:drop-shadow(0 0 6px gold)}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:16px}section a{display:flex;flex-direction:column;justify-content:space-between;background:#231f37;text-align:center;padding:16px;gap:12px;border-radius:4px;font:13px monospace}section img{width:100%;height:160px;object-fit:contain;image-rendering:pixelated}section img[src$=svg]{filter:invert(1)}.runner{height:96px;width:96px;background:url(assets/bot-run-sheet.png) 0 center/800% 100%;animation:run .72s steps(8) infinite;image-rendering:pixelated}@keyframes run{to{background-position:-768px 0}}@media(prefers-reduced-motion:reduce){.runner{animation:none}}input{vertical-align:middle;accent-color:#edae4b}button{background:none;border:solid transparent 16px;border-image:url(assets/button-normal.png) 64 fill;color:white;font:600 16px system-ui;padding:.25em 2em}button:hover{border-image-source:url(assets/button-hover.png)}button:active{border-image-source:url(assets/button-pressed.png)}
</style>
<h1>MMOBPG &nbsp; / &nbsp; Artwork proof</h1>
<div class="scene" id="hero">${layers.map(f=>'<img alt="" src="assets/'+f+'">').join('')}<img src="assets/duo-back.png" alt="" class="duo"><img src="assets/logo-full.png" alt="MMOBPG" class="logo"></div>
<p><label>Layer offset &nbsp;<input type="range" min="0" max="1" value="0" step=".01"></label> &nbsp; <button type="button">Toggle logo</button></p>
<script>
document.querySelector('input').oninput=e=>document.querySelectorAll('#hero img:not(.logo)').forEach((el,i)=>el.style.transform='translateY('+([0,2.1,1.3,1,.6,.35,.984][i]*e.target.value)+'%) scale('+(i===0?1.01:1)+')')
document.querySelector('button').onclick=()=>{let el=document.querySelector('.logo');el.hidden=!el.hidden}
</script>
<h2>World map</h2><div class="scene atlas"><img src="assets/world-map.png" alt="MMOBPG roads">${map.nodes.map(n=>'<a href="assets/'+n.marker+'" title="'+n.name+'" style="left:'+n.x/32+'%;top:'+n.y/20+'%"><img src="assets/'+n.marker+'" alt="'+n.name+'"></a>').join('')}</div>
`
for(let [name,re] of groups){
 html+='<h2>'+name+'</h2>'+(name.startsWith('Companion')?'<div class="runner"></div>':'')+'<section>'+sorted.filter(f=>re.test(f)).map(f=>'<a href="assets/'+f+'"><img loading="lazy" src="assets/'+f+'" alt="">'+f+'</a>').join('')+'</section>'
}
html+='<p><a href="assets/poster-a3.pdf">A3 print proof ↗</a> &nbsp; <a href="assets/film-loop.mp4">Silent loop ↗</a></p>'
fs.writeFileSync('../preview.html',html)
async function proof(){
let parts=[]
async function box(f,x,y,w,h){parts.push({left:x,top:y,input:await sharp(out+f+'.png').resize(w,h,{fit:'contain',background:'#00000000'}).png().toBuffer()})}
await box('hero-flat',0,0,960,540)
await box('logo-full',305,21,350,163)
await box('hero-mobile',970,0,304,540)
await box('climb',0,550,800,300)
await box('world-map',810,550,464,290)
for(let [i,k] of ['idle','run','tinker','win'].entries())await box('bot-'+k,6+i*140,864,132,132)
for(let i=0;i<3;i++)await box('rank-'+(i+1),590+i*123,870,116,116)
await box('board-offline',960,852,310,155)
await sharp({create:{width:1274,height:1014,channels:3,background:'#19152d'}}).composite(parts).png().toFile('../preview.png')
}
proof()
