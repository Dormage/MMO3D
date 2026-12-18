shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
uniform sampler2D field : repeat_disable, filter_linear_mipmap;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform bool waterfall;
varying vec3 world;

void vertex(){
	world=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	VERTEX.y+=.195*(1.-smoothstep(.14,.46,textureLod(field,(world.xz+128.)/256.,0.).a));
}

void fragment(){
	if (!FRONT_FACING) NORMAL=-NORMAL;
	vec2 p=world.xz;
	vec3 c;
	if(waterfall){
		vec3 n=mat3(INV_VIEW_MATRIX)*NORMAL;
		float across=abs(n.x)>abs(n.z) ? p.y : p.x;
		vec2 uv=vec2(across*.55,world.y*.043+TIME*.32);
		float streak=texture(vapor,uv).r*.58+texture(vapor,uv*vec2(2.4,.51)+vec2(0.,TIME*.14)).g*.42;
		c=mix(vec3(.055,.56,.78),vec3(.78,1.,1.),smoothstep(.21,.71,streak));
		c=mix(vec3(.58,.78,.93),c,smoothstep(-16.,-4.,world.y));
	}else{
		float depth=max(0.,texture(field,(p+128.)/256.).g-.25)*8.;
		vec2 ripple=texture(vapor,p*.141+vec2(TIME*.02,-TIME*.013)).rg-.5;
		vec2 uv=p/12.+.075*ripple;
		float lattice=texture(grain,uv+vec2(.013,.015)*TIME).b;
		float twin=texture(grain,uv.yx*1.27-vec2(.015,.006)*TIME).b;
		float wave=texture(vapor,p*vec2(.134,.475)+ripple*.076+vec2(.011,-.11)*TIME).g;
		float caustic=(lattice+twin)*.28+lattice*twin*.61;
		float bank=depth+.33*ripple.x+.12*wave;
		c=mix(vec3(.34,.932,.82),vec3(.016,.637,.70),smoothstep(.03,1.56,bank));
		c=mix(c,vec3(.064,.417,.609),smoothstep(1.28,5.3,bank+1.4*ripple.y));
		float foam=1.-smoothstep(.14,.42,bank+.083*sin(TIME*2.7));
		foam+=.52*(1.-smoothstep(.022,.082,abs(bank-.51-.11*sin(TIME*2.3+p.x))))*(.5+ripple.y);
		float glint=smoothstep(.765,.915,wave+.24*ripple.y);
		c+=vec3(.23,.66,.69)*caustic*(1.-smoothstep(1.,5.,depth));
		// Isolated rings on the quiet water. Stagger the origins in a grid
		// and let both wavelets fade out before they reach a tile edge.
		vec2 pool=p/5.6;
		vec2 id=floor(pool);
		vec2 seed=fract(sin(vec2(dot(id,vec2(23.41,51.57)),dot(id,vec2(17.53,39.89))))*4431.1);
		float age=fract(TIME*.25+seed.x);
		float r=length(fract(pool)-.5+.32*(seed-.5)+ripple*.014);
		float front=age*.348-r;
		float crest=min(abs(front),abs(front-.051));
		float eddy=(1.-smoothstep(.002,.012,crest))*smoothstep(.0,.13,age)*(1.-smoothstep(.22,.91,age));
		c+=vec3(.245,.29,.26)*eddy*smoothstep(.54,1.32,depth);
		c=mix(c,vec3(.89,1.,.98),clamp(foam+glint,0.,1.));
		c+=vec3(.084,.122,.16)*(wave-.42);
	}
	ALBEDO=c*(waterfall ? .21 : .62);
	EMISSION=c*(waterfall ? 1.01 : .62);
	ROUGHNESS=.24;
}
