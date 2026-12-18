shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, fog_disabled;
uniform sampler2D vapor : repeat_enable,filter_linear_mipmap;
uniform bool sparks = false;
varying float age;
varying float phase;
varying float fade;

void vertex() {
	float s=INSTANCE_CUSTOM.x;
	phase=INSTANCE_CUSTOM.y*6.283;
	age=fract(TIME*INSTANCE_CUSTOM.w+INSTANCE_CUSTOM.z);
	float a=age*age;
	vec3 origin=MODEL_MATRIX[3].xyz;
	float drift=sin(phase+TIME*1.43+age*7.)*.42;
	vec3 wind=vec3(a*4.68+drift*age,.54+6.84*age,age*.57+cos(phase*3.+age*4.)*age*.52);
	if(sparks) wind=vec3(a+drift+cos(phase)*.32,.42+age*2.58,.44*sin(phase+age*3.));
	vec3 view=(VIEW_MATRIX*vec4(origin+wind*s,1.)).xyz;
	fade=(1.-smoothstep(33.,65.,length(view)))*smoothstep(.0,.14,age)*(1.-smoothstep(.43,1.,age));
	vec2 size=sparks?vec2(.054,.126):vec2(1.76+age*3.21);
	vec2 offset=VERTEX.xy*size;
	if(!sparks) {
		float angle=phase+age;
		offset=mat2(vec2(cos(angle),sin(angle)),vec2(-sin(angle),cos(angle)))*offset;
	}
	POSITION=PROJECTION_MATRIX*vec4(view+vec3(offset*s*step(.001,fade),0.),1.);
}

void fragment() {
	float r=length(UV-.5);
	if(sparks) {
		ALBEDO=mix(vec3(1.95,.898,.126),vec3(1.37,.1,.027),age);
		ALPHA=fade*(1.-smoothstep(.19,.5,r));
	} else {
		vec2 noise=texture(vapor,UV*.493+vec2(phase,age*.16)).rg;
		float cloud=smoothstep(.21,.89,noise.x*.65+noise.y*.72)*(1.-smoothstep(.11,.497,r));
		vec3 ash=mix(vec3(.046,.036,.059),vec3(.428,.391,.462),noise.x*noise.x);
		ALBEDO=mix(vec3(.544,.278,.154),ash,smoothstep(.054,.271,age));
		ALPHA=cloud*fade*.848;
	}
}
