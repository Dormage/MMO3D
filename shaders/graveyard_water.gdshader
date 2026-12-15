shader_type spatial;
render_mode unshaded,cull_disabled,depth_draw_never;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture,filter_nearest;
uniform sampler2D vapor : filter_linear_mipmap,repeat_enable;
varying vec3 w;
void vertex(){ w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
	vec4 view=INV_PROJECTION_MATRIX*vec4(depth_to_ndc(SCREEN_UV,texture(depth_tex,SCREEN_UV).r),1.0);
	float d=max(0.0,VERTEX.z-view.z/view.w);
	float v=texture(vapor,w.xz*0.06+TIME*vec2(0.007,-0.009)).r;
	float r=texture(vapor,w.zx*0.16-TIME*0.012).r;
	float band=d+0.23*(v-0.45);
	vec3 water=mix(vec3(0.13,0.61,0.44),vec3(0.023,0.105,0.16),smoothstep(0.0,1.35,band));
	float light=smoothstep(0.66,0.9,r)*smoothstep(0.45,0.68,v);
	ALBEDO=water*(0.6+0.76*v)+vec3(0.47,1.0,0.71)*(light*0.46+0.35*(1.0-smoothstep(0.015,0.09,abs(band-0.08))));
	ALPHA=0.88;
}
