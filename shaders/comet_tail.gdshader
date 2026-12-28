shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Camera-facing streak. The instance's Y axis runs from the head to the end of
// the tail. INSTANCE_CUSTOM: half width, plume (0 clean streak, 1 burning), seed.
varying flat vec4 info;
varying flat float power;

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
void vertex() {
	info = INSTANCE_CUSTOM;
	power = COLOR.a;
	float u = UV.x;
	vec3 head = MODEL_MATRIX[3].xyz;
	vec3 back = MODEL_MATRIX[1].xyz;
	vec3 p = head+back*u;
	vec3 side = normalize(cross(back,CAMERA_POSITION_WORLD-p)+vec3(.00001));
	float wide = info.x*mix(1.0-.75*u,1.0-u*u*.8,info.y);
	p += side*(UV.y*2.0-1.0)*wide;
	VERTEX = (inverse(MODEL_MATRIX)*vec4(p,1.0)).xyz;
}
void fragment() {
	float u = UV.x;
	float v = abs(UV.y*2.0-1.0);
	float body = pow(1.0-v,1.4)*pow(1.0-u,1.3);
	// Flames stream backwards and tear into strands towards the end.
	float strands = noise(vec2(u*4.0-TIME*9.0,UV.y*7.0+info.z*20.0))*.6+noise(vec2(u*9.0-TIME*15.0,UV.y*15.0))*.4;
	float torn = smoothstep(-.05+.5*u,.35+.5*u,strands*(.4+.6*(1.0-v)));
	float plume = pow(1.0-v,.7)*pow(1.0-u,.55)*torn*smoothstep(0.0,.06,u);
	float mask = mix(body,plume,info.y)*power;
	float hot = pow(1.0-v,5.0)*pow(1.0-u,2.2);
	vec3 hue = mix(COLOR.rgb,COLOR.rgb*vec3(.72,.45,1.15),u*info.y);
	ALBEDO = (hue*1.5+mix(COLOR.rgb,vec3(1.0),.5)*hot*.6)*mask;
	ALPHA = clamp(mask*.9,0.0,1.0);
}
