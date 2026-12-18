shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, fog_disabled;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform bool smoke;
varying float age;
varying float fade;
varying float seed;

void vertex() {
	vec3 base=MODEL_MATRIX[3].xyz;
	seed=INSTANCE_CUSTOM.x;
	float t=TIME;
	float s=INSTANCE_CUSTOM.w;
	float phi=INSTANCE_CUSTOM.z*6.283;
	age=fract(INSTANCE_CUSTOM.y+t*(smoke?.22:.135+seed*.074));
	vec3 drift;
	vec2 size;
	float angle=phi+t*.34;
	if(smoke) {
		drift=vec3(3.45*age*age+age*.44*sin(phi+t),3.7*age,age*.4*cos(angle));
		size=vec2(.72+age*2.35);
	} else {
		drift=vec3(4.1*age+(seed-.5)*3.+.54*sin(t*2.+phi),.86-4.*age,
			1.17*cos(phi)+.61*sin(angle*2.33));
		size=vec2(.107,.058+.035*cos(phi+t*4.));
		angle+=t*2.9;
	}
	vec3 view=(VIEW_MATRIX*vec4(base+s*drift,1.)).xyz;
	fade=(1.-smoothstep(27.,52.,length(view)))*smoothstep(0.,.11,age)*(1.-smoothstep(.67,1.,age));
	vec2 v=VERTEX.xy*size*s;
	v=mat2(vec2(cos(angle),sin(angle)),vec2(-sin(angle),cos(angle)))*v;
	POSITION=PROJECTION_MATRIX*vec4(view+vec3(v*step(.01,fade),0.),1.);
}

void fragment() {
	float r=length(UV-.5);
	if(smoke) {
		float g=texture(vapor,UV*.63+vec2(seed,age*.39)).g;
		ALBEDO=mix(vec3(.594,.553,.52),vec3(1.,.945,.862),g);
		ALPHA=fade*smoothstep(.22,.82,g)*(1.-smoothstep(.07,.5,r))*.466;
	} else {
		ALBEDO=mix(vec3(1.18,.365,.429),vec3(1.26,.866,.773),seed);
		ALPHA=fade*(1.-smoothstep(.36,.5,r));
	}
}
