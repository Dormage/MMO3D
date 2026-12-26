shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D moor : filter_linear_mipmap,repeat_disable;
uniform sampler2D soil : source_color,filter_linear_mipmap,repeat_enable;
#include "res://shaders/winters_maw.gdshaderinc"
uniform sampler2D field : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	// The separate road overlay cuts through the bridge at a shallow angle.
	// Sink just its raised vertices in the render pass, preserving the walk mesh.
	if (w.x>93. && w.x<115. && abs(w.z+8.)<3.8 && w.y>1.3) VERTEX.y-=.21;
}

float line(float d,float width) { return 1.-smoothstep(width,width+.026,abs(d)); }

// Inlaid eight-pointed compass, cut into the same surface as the roads.
vec3 compass(vec2 p,float wear,vec3 base) {
	float r=length(p);
	float a=atan(p.y,p.x+.0001);
	float tip=abs(cos(4.*a));
	float edge=1.05+pow(tip,6.)*(1.12+.32*cos(4.*a));
	float border=line(r-3.04,.054)+line(r-2.67,.022)+line(r-2.93,.014);
	float teeth=line(r-2.805,.092)*smoothstep(.85,.96,cos(a*48.));
	float rays=line(r-edge,.052)+line(r-.57,.034)+line(r-.43,.016);
	vec3 slate=base*vec3(.39,.55,.69);
	slate+=vec3(.027,.047,.061)*(1.-smoothstep(edge-.1,edge,r))*step(0.,sin(8.*a));
	vec3 brass=mix(vec3(.47,.286,.117),vec3(.88,.64,.317),wear);
	vec3 inlay=mix(slate,brass,clamp(border+teeth+rays,0.,1.));
	inlay+=vec3(.04,.44,.38)*line(r-2.58,.018)*smoothstep(.28,.65,wear);
	return mix(base,inlay,1.-smoothstep(3.1,3.16,r));
}

void fragment() {
	vec2 p=w.xz;
	vec2 uv=(p+128.)/256.;
	vec3 f=texture(moor,uv).rgb;
	vec4 light=texture(field,uv);
	vec4 g=texture(grain,p*.107);
	vec4 detail=texture(grain,p*.254);
	float l=texture(soil,p*.37).r;
	float moss=smoothstep(.34,.73,f.g*.56+g.r*.34+detail.r*.22);
	vec3 earth=mix(vec3(.127,.1,.132),vec3(.093,.183,.137),moss);
	earth=mix(earth,vec3(.214,.246,.151),smoothstep(.53,.87,f.b)*moss*.71);
	earth*=.15+l*1.14+detail.a*.93+g.r*.4;
	float path=smoothstep(.23,.66,f.r+(detail.r-.5)*.49+(g.r-.5)*.38);
	vec3 bed=vec3(.265,.193,.144)*(.34+l*1.47+detail.r*.51);
	vec3 paving=mix(vec3(.218,.249,.272),vec3(.414,.337,.267),g.r);
	paving*=max(.11,(g.g-.22)*2.65)*(.6+l+detail.r*.4);
	vec3 clay=mix(bed,paving,smoothstep(.25,.68,f.r*.54+f.b*.31+detail.r*.19-g.b*.22));
	vec3 c=mix(earth,clay,path);
	if(dot(p,p)<11.) c=compass(p,g.r,c);
	float puddle=smoothstep(.595,.687,f.g*.46+f.b*.24+g.r*.28+.15*(1.-detail.a))*(1.-path*.85);
	c=mix(c,c*vec3(.27,.58,.67),puddle);
	float wet=smoothstep(.12,.54,light.g+.062*(g.r-.5));
	c*=1.-.48*wet;
	float ao=(1.-light.r*.74)*(1.-light.a*.42);
	c=mix(c,sqrt(max(c,vec3(0.))),.39)*(1.-path*.16);
	ALBEDO=c*.73*ao;
	EMISSION=(c*.36+vec3(.031,.035,.047)+vec3(.014,.036,.053)*puddle+light.b*vec3(.33,.096,.018)
		+vec3(.077,.235,.025)*wet*wet*(g.r+.52))*ao;
	ROUGHNESS=mix(.88,.4,puddle);
	float ice=rime(w,detail.r,false);
	ALBEDO=mix(ALBEDO,vec3(.3,.59,.87)*(.46+c+g.g*.26)*ao,ice);
	EMISSION+=vec3(.08,.22,.38)*ice*(.26+detail.r+g.g*.4)*ao;
	ROUGHNESS=mix(ROUGHNESS,.21,ice);
}
