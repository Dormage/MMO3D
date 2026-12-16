shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add;
uniform float age;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying float life;
varying float seed;
varying float spark;
void vertex(){
	seed=fract(float(INSTANCE_ID)*.618034);
	spark=step(48.,float(INSTANCE_ID));
	life=fract(age*1.35+seed);
	float born=age-life/1.35;
	float pressure=smoothstep(0.,.26,born)*(1.-smoothstep(1.42,1.95,born));
	float curl=seed*39.+life*5.;
	float spread=life*(.34+seed*.69+spark*.8);
	vec3 p=vec3(cos(curl)*spread,sin(curl)*spread+life*life*(1.15+spark),-life*8.)*pressure;
	float size=mix(.49+life*2.4,.084,spark)*pressure;
	vec3 center=(MODELVIEW_MATRIX*vec4(p,1.)).xyz;
	VERTEX=vec3(VERTEX.xy*size,0.);
	MODELVIEW_MATRIX=mat4(1.);
	MODELVIEW_MATRIX[3]=vec4(center,1.);
}
void fragment(){
	float noise=texture(vapor,UV*.63+vec2(seed,age*.54)).r;
	float mask=1.-smoothstep(.06,.5,length(UV-.5)+(.5-noise)*.36);
	vec3 tint=mix(vec3(.014,.54,1.),vec3(.002,.085,.85),smoothstep(.04,.62,life));
	ALBEDO=mix(tint,vec3(.3,.96,1.),spark);
	ALPHA=mask*mix(.32,1.,spark)*(1.-smoothstep(.61,1.,life));
}
