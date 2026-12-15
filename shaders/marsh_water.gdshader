shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_map : hint_depth_texture,filter_nearest;
uniform sampler2D vapor : filter_linear_mipmap,repeat_enable;
varying vec3 w;
void vertex(){ w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
	vec4 view=INV_PROJECTION_MATRIX*vec4(depth_to_ndc(SCREEN_UV,texture(depth_map,SCREEN_UV).r),1.0);
	float depth=max(0.0,VERTEX.z-view.z/view.w);
	vec2 p=w.xz;
	vec2 flow=texture(vapor,p*0.042+TIME*vec2(-0.006,0.008)).rg;
	float eddy=texture(vapor,p.yx*0.089+TIME*vec2(-0.014,-0.002)).r;
	float wave=sin(p.x*2.7+p.y*5.2+flow.r*10.0+TIME*1.6);
	float d=depth+0.12*(flow.r-0.5)+wave*0.016;
	vec3 water=mix(vec3(0.34,0.62,0.43),vec3(0.052,0.34,0.32),smoothstep(0.0,0.61,d));
	water=mix(water,vec3(0.028,0.145,0.208),smoothstep(0.53,1.63,d));
	float glints=smoothstep(0.88,1.0,wave)*smoothstep(0.58,0.82,eddy);
	float foam=(1.0-smoothstep(0.018,0.11,abs(d-0.095)))*smoothstep(0.24,0.6,eddy);
	ALBEDO=water*(0.78+flow.g*0.44)+vec3(0.72,0.91,0.82)*(foam*0.46+glints*0.38);
	ALPHA=mix(0.62,0.96,smoothstep(0.0,0.7,d));
}
