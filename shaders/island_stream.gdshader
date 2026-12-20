shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler2D field : filter_linear_mipmap, repeat_enable;
varying vec3 w;

void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX,1.0)).xyz;
	VERTEX.y += 0.018*sin(w.x*2.7+TIME*1.6)+0.011*cos(w.z*3.1-TIME);
}
void fragment() {
	if (max(abs(w.x),abs(w.z)) > 125.05) discard;
	vec4 view = INV_PROJECTION_MATRIX*vec4(depth_to_ndc(SCREEN_UV,texture(depth_tex,SCREEN_UV).r),1.0);
	float depth = max(0.0,VERTEX.z-view.z/view.w);
	vec2 uv = w.xz;
	float n = texture(field,uv*0.042+TIME*vec2(-0.009,-0.014)).b;
	float m = texture(field,uv.yx*0.083+TIME*vec2(-0.017,0.006)).b;
	float tide = sin(uv.x*2.0-uv.y*4.4+TIME*2.0+n*12.0);
	float ripples = smoothstep(0.82,1.0,tide)*smoothstep(0.48,0.72,m);
	float band = depth+0.21*(n-0.5)+0.025*tide;
	vec3 col = mix(vec3(0.29,0.78,0.71),vec3(0.037,0.43,0.52),smoothstep(0.0,0.55,band));
	col = mix(col,vec3(0.043,0.19,0.34),smoothstep(0.36,1.55,band));
	float foam = 1.0-smoothstep(0.035,0.11,abs(band-0.065));
	col *= 0.84+0.34*n;
	col += vec3(0.48,0.76,0.78)*(ripples*0.48+foam*0.73);
	ALBEDO = col;
	ALPHA = mix(0.68,0.94,smoothstep(0.0,0.5,depth));
}
