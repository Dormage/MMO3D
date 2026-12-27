shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform sampler2D field_map : filter_linear_mipmap,repeat_disable;
#include "res://shaders/shoal.gdshaderinc"
uniform bool simple;
varying vec2 p;
void vertex() {
	p = VERTEX.xz;
}
void fragment() {
	// Two wave trains distort a shallow mineral bed and the reflected sky.
	vec4 a = texture(grain,p*vec2(.046,.137)+TIME*vec2(.008,-.041));
	vec4 b = texture(grain,p.yx*vec2(.134,.083)+TIME*vec2(.033,.012));
	float slope = (a.r+b.r-1.)*.64;
	float metres = (.5-texture(field_map,p*(5./2048.)+.5).b)*16.;
	float depth = smoothstep(-.4,6.6,metres+slope+COLOR.r*.34);
	float crest = sin(metres*10.+a.r*3.4+TIME*2.35);
	float fringe = (1.-smoothstep(.08,.98,metres+.26*slope))*smoothstep(.27,.96,crest+.38*b.r);
	vec3 shallow = vec3(.215,.623,.549);
	vec3 deep = vec3(.061,.244,.335);
	vec3 lake = mix(shallow,deep,depth);
	float caustic = (1.-smoothstep(.04,.23,min(a.b,b.b)))*(1.-depth);
	float sky = texture(grain,p*.022+vec2(slope*.112,TIME*.001)).r;
	float glint = smoothstep(.32,.435,slope)*smoothstep(.32,.64,sky);
	if (!simple) {
		vec4 fine = texture(grain,p*vec2(.12,.43)+vec2(.08*slope,TIME*.051));
		glint += smoothstep(.75,.86,fine.r+.56*slope)*.61;
		shallow *= .7+.56*fine.g;
		lake = mix(lake,shallow,.32*(1.-depth));
		lake = shoal(lake,p+vec2(.13,-.09)*slope,metres,TIME);
		// Occasional double rings like fish surfacing near the lily beds.
		vec2 cell = floor(p/7.);
		float seed = fract(dot(cell,vec2(.371,.793)));
		vec2 centre = cell*7.+vec2(2.+3.*seed,2.+3.*fract(9.*seed));
		float age = fract(TIME*.24+seed);
		float ring = abs(length(p-centre)-age*3.1+.09*slope);
		float width = max(.035,fwidth(ring));
		glint += .46*(1.-smoothstep(.0,width,abs(ring-.105)))*smoothstep(.04,.12,age)
				*(1.-smoothstep(.19,.53,age))*(1.-depth);

	}
	lake *= .66+.49*sky+.5*slope;
	ALBEDO = mix(lake,vec3(.71,.95,.92),fringe*.78);
	EMISSION = vec3(.50,.83,1.)*(glint+.17*caustic+.038)+vec3(.051,.069,.083)*sky;
}
