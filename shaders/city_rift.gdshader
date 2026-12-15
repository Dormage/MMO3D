shader_type spatial;
render_mode cull_disabled,unshaded;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying vec3 w;
void vertex(){w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 uv=w.xz*0.095;
	float heat=texture(vapor,uv+TIME*vec2(0.034,0.012)).r;
	float crust=texture(vapor,uv*2.7+heat*0.21-TIME*0.015).g;
	float vein=1.0-smoothstep(0.02,0.095,abs(crust-0.48));
	ALBEDO=mix(vec3(0.18,0.025,0.02),vec3(1.0,0.22,0.023),smoothstep(0.22,0.74,heat))+vec3(1.45,0.54,0.051)*vein;
}
