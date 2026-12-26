shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
uniform sampler2D sand : filter_linear_mipmap,repeat_enable;
uniform sampler2D shade : filter_linear_mipmap,repeat_disable;
uniform bool simple;
// XZ origin, radius, seconds from contact. An inactive pulse has zero radius.
uniform vec4 sunfire;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}

float noise21(vec2 cell) {
	vec3 v=fract(cell.xyx*vec3(.1031,.103,.0973));
	v+=dot(v,v.yzx+33.33);
	return fract((v.x+v.y)*v.z);
}

// An eight-pointed lapis sun with a band of inset gold diamonds.
vec3 compass(vec2 p,vec3 under,float wear) {
	float angle=atan(p.y,p.x+.00001);
	float r=length(p);
	float star=max(max(abs(p.x),abs(p.y)),dot(abs(p),vec2(.7071)));
	float d=abs(star-.84);
	float tile=d+.13*(1.-abs(cos(16.*angle)));
	float spoke=step(.02,sin(16.*angle+r*1.1));
	vec3 lapis=mix(vec3(.026,.151,.22),vec3(.022,.407,.407),spoke);
	vec3 gold=vec3(.982,.577,.144);
	vec3 white=vec3(.964,.801,.565);
	float tip=.717+.106*cos(8.*angle);
	vec3 c=mix(lapis,white,step(tip,r));
	if(abs(tip-r)<.022 || abs(star-.735)<.016) c=gold;
	if(d<.082) c=tile<.052?white:mix(lapis,vec3(.118,.18,.245),.38);
	if(abs(d-.083)<.018 || abs(star-.986)<.014) c=gold;
	if(r<.19) c=mix(white,gold,step(.13,r));
	return mix(under,c,(1.-smoothstep(.988,1.,star))*(1.-.53*wear));
}

void fragment() {
	vec2 p=w.xz;
	vec4 g=texture(sand,p*.044);
	vec4 s=texture(sand,p*.187);
	vec4 o=texture(sand,p*.015);
	float ao=texture(shade,(p+vec2(96.,48.))/192.).r;
	vec2 q=p+.047*(vec2(g.b,s.b)-.5);
	float drift=.54*g.r+.32*o.r+.14*s.r;
	vec3 earth=mix(vec3(.522,.233,.123),vec3(1.,.693,.331),drift);
	float flow=texture(sand,p*vec2(.037,.053)+.019*vec2(o.r,g.r)).a;
	earth*=.78+.21*flow+.24*s.b+.04*g.b;
	vec2 row=q*vec2(.957,1.71);
	row.x+=.5*mod(floor(row.y),2.);
	vec2 edge=abs(fract(row)-.5);
	float seam=max(edge.x,edge.y);
	float line=smoothstep(.441,.493,seam);
	float bevel=smoothstep(.403,.475,seam)-line;
	float variance=noise21(floor(row));
	vec3 tile=mix(vec3(.514,.304,.212),vec3(.924,.752,.501),variance*.47+.4*g.r+.18*s.r);
	tile*=.78+.265*s.b+.166*g.b-.36*line+.13*bevel;
	float outer=max(abs(p.x),abs(p.y));
	float road=abs(p.x+.36*sin(p.y*.35));
	float road_width=5.43+1.65*sin(p.y*.094)+2.38*(o.r-.5);
	float paving=1.-smoothstep(42.,44.,outer);
	float promenade=1.-smoothstep(road_width-1.,road_width+1.35,road+2.81*(g.r-.5));
	promenade*=1.-smoothstep(119.,148.,p.y);
	paving=max(paving,promenade*smoothstep(40.,44.,p.y));
	float dry=smoothstep(.49,.74,drift+.08*s.b+.09*step(62.,p.y));
	vec3 c=mix(earth,tile,paving*(1.-.87*dry));
	if(outer<45.) {
		float lane=abs(p.x);
		float alley=abs(p.y-18.5);
		float trim=min(abs(lane-3.3),abs(alley-3.3));
		float edge_t=1.-smoothstep(.13,.21,trim);
		float weave=abs(fract((p.x+p.y)*1.3)-.5);
		vec3 border=mix(vec3(.044,.27,.302),vec3(.876,.55,.18),step(.43,weave+trim));
		c=mix(c,border,edge_t*(1.-dry)*smoothstep(1.,5.,p.y)*(1.-smoothstep(12.,18.,lane)));
		if(length(p-vec2(0.,18.5))<7.) c=compass((p-vec2(0.,18.5))/6.35,c,dry);
		if(length(p-vec2(0.,6.))<2.6) c=compass((p-vec2(0.,6.))/2.2,c,dry);
		if(length(p-vec2(.5,-9.))<5.) c=compass((p-vec2(.5,-9.))/4.5,c,dry);
	} else if(p.y>59.) {
		float rut=1.-smoothstep(.032,.145,abs(road-1.11));
		c*=1.-.201*rut*smoothstep(58.,82.,p.y)*(1.-smoothstep(134.,153.,p.y));
		if(length(p-vec2(0.,70.))<4.) c=compass((p-vec2(0.,70.))/3.16,c,dry);
		if(length(p-vec2(0.,137.))<9.) c=compass((p-vec2(0.,137.))/7.6,c,dry);
	}
	c*=.96+.12*g.g-.56*ao;
	if(!simple) {
		float passing=texture(sand,p*.007+TIME*vec2(-.005,.002)).r;
		c*=.872+.237*passing;
	}
	if(dot(NORMAL,VIEW_MATRIX[1].xyz)<0.) NORMAL=-NORMAL;
	ALBEDO=c*.769;
	EMISSION=c*vec3(.445,.42,.438)+vec3(.132,.126,.159);
	ROUGHNESS=.88;
	vec2 offset=p-sunfire.xy;
	if(sunfire.z>0. && dot(offset,offset)<sunfire.z*sunfire.z){
		float r=length(offset)/sunfire.z;
		float t=sunfire.w;
		float a=atan(offset.y,offset.x+.0001);
		float crust=textureLod(sand,p*.39,0.).r;
		float rim=1.-smoothstep(.76,1.,r+.14*(crust-.5));
		float front=exp(-19.*abs(r-t*1.94+.14*(g.g-.5)));
		float swept=smoothstep(.0,.11,t-r*.45)*rim;
		float split=abs(sin(a*6.+sin(24.*r)*.24+2.9*(crust-.5)));
		float vein=exp(-split*9.);
		float coal=smoothstep(.33,.79,.52*g.r+.48*crust+.3*vein);
		float scorch=swept*(.23+.46*crust+.17*vein)*(1.-smoothstep(.88,3.8,t));
		float heat=swept*(1.-smoothstep(.41,1.71,t));
		ALBEDO*=1.-.62*scorch;
		EMISSION*=1.-.65*scorch;
		EMISSION+=vec3(2.4,.48,.034)*(front*rim+heat*(.17+.59*coal+vein));
		EMISSION+=vec3(1.,.12,.006)*scorch*coal*(.41+.18*sin(11.*t+crust*46.));
	}
}
