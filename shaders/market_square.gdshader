shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D atlas : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D paths : filter_linear_mipmap, repeat_disable;
uniform sampler2D cloud : filter_linear_mipmap, repeat_enable;
uniform bool simple;
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
}

// Pale sandstone in the lanes, arcs of smaller stones around the market sun.
vec2 setts(vec2 v) {
	vec2 cell=abs(fract(v)-.5);
	vec2 edge=smoothstep(vec2(.39,.34),vec2(.495),cell);
	float shade=fract(dot(floor(v),vec2(.6711,.4387)));
	return vec2(.8+.24*shade,max(edge.x,edge.y));
}

void fragment() {
	vec2 p=world.xz;
	vec2 q=p-vec2(-1.65,7.25);
	float r=length(q);
	vec3 grain=texture(cloud,p*.134).rgb;
	vec2 offset=grain.rg-.5;
	vec3 f=texture(paths,(p+vec2(55.,50.)+offset*.32)/110.).rgb;
	float base=texture(atlas,UV).r;
	float patch=texture(cloud,p*.032).r;
	float coarse=.38*grain.g+.47*patch+.15*grain.r;
	float trail=smoothstep(.22,.74,f.g+.49*(grain.r-.5));
	vec3 greens=mix(vec3(.117,.243,.094),vec3(.343,.436,.165),smoothstep(.04,.91,coarse));
	greens*=.72+.35*grain.g+base*.24;
	vec3 soil=mix(greens,vec3(.561,.347,.18)*(.72+.46*grain.g),trail);
	float square=1.-smoothstep(4.7,6.6,r);
	vec2 grid=(p+offset*.072)*vec2(1.65,2.65);
	grid.x+=mod(floor(grid.y),2.)*.5;
	vec2 stone=setts(grid);
	float a=atan(q.y,q.x+.00001);
	if(r<6.65) {
		float ring=r*3.2;
		float count=floor((floor(ring)+.5)*3.95);
		vec2 arc=setts(vec2((a/6.283185+.5)*count+.5*mod(floor(ring),2.),ring)+offset*.075);
		stone=mix(stone,arc,square);
	}
	float moss=smoothstep(.51,.72,coarse);
	vec3 limestone=mix(vec3(.347,.302,.238),vec3(.551,.452,.324),grain.g);
	limestone=mix(limestone,vec3(.595,.424,.252),.45*square);
	limestone*=stone.x*(.84+.16*grain.r+.11*base);
	limestone=mix(limestone,mix(vec3(.2,.146,.11),greens*.7,moss),.56*stone.y);
	float paving=smoothstep(.18,.73,f.r+offset.x*.54);
	// The north lane now skirts the farm enclosure.
	float pen=max(abs(p.x-2.65)-2.94,abs(p.y+20.35)-4.18);
	paving*=smoothstep(-.33,.12,pen);
	vec3 c=mix(soil,limestone,paving);
	if(r<2.24) {
		// Inlaid compass, scalloped cloisonné sun and alternating border tiles.
		float theta=abs(mod(a+.392699,.785398)-.392699);
		float tip=abs(mod(a,.785398)-.392699);
		float ray=smoothstep(-.025,.025,1.48-r*(cos(theta)+3.79*sin(theta)));
		float short_ray=smoothstep(-.025,.025,1.02-r*(cos(tip)+2.62*sin(tip)));
		float line=1.-smoothstep(.026,.06,min(abs(r-1.6),abs(r-1.91)));
		float ring=smoothstep(1.53,1.58,r)*(1.-smoothstep(1.94,1.99,r));
		vec3 gold=vec3(.94,.528,.112)*(.71+.5*grain.r);
		vec3 ink=mix(vec3(.022,.103,.155),vec3(.037,.265,.279),grain.g);
		vec3 mosaic=mix(ink,vec3(.847,.691,.413),short_ray);
		mosaic=mix(mosaic,gold*mix(.68,1.2,step(0.,sin(8.*a))),ray);
		mosaic=mix(mosaic,mix(ink,vec3(.706,.303,.121),step(.5,fract(a*5.09296))),ring);
		mosaic=mix(mosaic,gold,max(line,1.-smoothstep(.325,.36,r)));
		mosaic=mix(mosaic,ink,1.-smoothstep(.218,.245,r));
		mosaic=mix(mosaic,vec3(.22,.833,.871),1.-smoothstep(.135,.182,r));
		c=mix(c,mosaic,1.-smoothstep(1.99,2.07,r));
	}
	float light=1.;
	if(!simple) light=.88+.16*smoothstep(.16,.71,texture(cloud,p*.021+TIME*vec2(.0018,-.0031)).r);
	c*=light*(1.-.49*f.b);
	ALBEDO=c;
	EMISSION=c*vec3(.146,.151,.172);
	ROUGHNESS=.94;
}
