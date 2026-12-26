const fs=require('fs'),{PNG}=require('pngjs'),sharp=require('sharp');
const out='../assets/',ink='100e20',gold=['482134','823b23','b96529','edae4b','ffdc79','fff4c4'],slate=['16152a','28233d','403856','615774','8c8395','ccc4c0'],violet=['311557','602090','9e3ed2','dc71ff','f9c5ff','ffffff'];
const pal={};
function canvas(w,h=w){
 let p=new PNG({width:w,height:h}),d=p.data;
 function get(x,y){return x>=0&&x<w&&y>=0&&y<h&&d[(y*w+x)*4+3]}
 function dot(x,y,c){x=Math.round(x);y=Math.round(y);if(x<0||y<0||x>=w||y>=h)return; d.writeUInt32BE(!c?0:(pal[c]??=parseInt(c+'ff',16)),(w*y+x)*4)}
 function rect(x,y,r,b,c){for(let j=y;j<=b;j++)for(let i=x;i<=r;i++)dot(i,j,c)}
 function line(x,y,r,b,c){let n=Math.max(Math.abs(r-x),Math.abs(y-b),1);for(let i=0;i<=n;i++)dot(x+(r-x)*i/n,y+(b-y)*i/n,c)}
 function poly(a,c){for(let y=0;y<h;y++){let q=[];for(let i=0;i<a.length;i+=2){let j=(i+2)%a.length;if((a[i+1]>y)!=(a[j+1]>y))q.push(a[i]+(y-a[i+1])*(a[j]-a[i])/(a[j+1]-a[i+1]))}q.sort((a,b)=>a-b);for(let i=0;i<q.length;i+=2)line(Math.round(q[i]),y,Math.round(q[i+1]),y,c)}for(let i=0;i<a.length;i+=2)line(a[i],a[i+1],a[(i+2)%a.length],a[(i+3)%a.length],c)}
 function oval(x,y,a,b,c){for(let j=-b;j<=b;j++){let i=Math.round(a*Math.sqrt(1-j*j/b/b));rect(x-i,y+j,x+i,y+j,c)}}
 function gem(x,y,r,pal=violet){for(let j=-r;j<=r;j++)for(let i=-r+Math.abs(j);i<=r-Math.abs(j);i++){let t=Math.abs(i)+Math.abs(j);dot(x+i,y+j,t==r?ink:t==r-1?gold[j+i*.55<0?4:2]:t==r-2?pal[0]:pal[i<=0?(j<=0?4:2):j<=0?2:1])}dot(x-1,y-1,pal[5])}
 function paste(a,x=0,y=0,c=null){for(let j=0;j<a.h;j++)for(let i=0;i<a.w;i++)if(a.get(i,j))dot(i+x,j+y,c||a.d.toString('hex',4*(a.w*j+i),4*(a.w*j+i)+3))}
 function stroke(a,n=1,c=ink){for(let y=-n;y<=n;y++)for(let x=-n;x<=n;x++)paste(a,x,y,c);paste(a)}
 function svg(name){let path='';for(let j=0;j<h;j++){for(let i=0;i<w;i++){if(!get(i,j))continue;let x=i;while(get(i+1,j))i++;let n=i-x+1;path+='M'+x+' '+j+'h'+n+'v1h-'+n+'z'}}fs.writeFileSync(out+name+'.svg','<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' '+h+'" shape-rendering="crispEdges"><path fill="currentColor" d="'+path+'"/></svg>')}
 function buf(){return PNG.sync.write(p)}
 async function save(name,s=1){await sharp(buf()).resize(w*s,h*s,{kernel:'nearest'}).png().toFile(name.includes('/')?name+'.png':out+name+'.png')}
 return {w,h,d,dot,get,rect,line,poly,oval,gem,paste,stroke,svg,save,buf}
}
module.exports={fs,sharp,out,canvas,ink,gold,slate,violet}
