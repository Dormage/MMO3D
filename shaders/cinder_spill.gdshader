shader_type spatial;
render_mode unshaded, blend_add, fog_disabled, depth_draw_never, depth_test_disabled, cull_disabled;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
varying vec3 source;
varying float inverse_radius;
varying float intensity;

void vertex() {
	source=(VIEW_MATRIX*MODEL_MATRIX)[3].xyz;
	source+=VIEW_MATRIX[1].xyz*.38;
	float t=TIME+INSTANCE_CUSTOM.y*3.;
	float flicker=.947+.115*sin(t*7.7)+.052*sin(t*13.4);
	intensity=flicker*(1.-smoothstep(32.,53.,length(source)));
	float radius=INSTANCE_CUSTOM.x*4.74;
	inverse_radius=1./radius;
	POSITION=PROJECTION_MATRIX*vec4(source+vec3(VERTEX.xy*radius*2.22*step(.001,intensity),0.),1.);
}

void fragment() {
	vec4 point=INV_PROJECTION_MATRIX*vec4(depth_to_ndc(SCREEN_UV,texture(depth_tex,SCREEN_UV).r),1.);
	vec3 d=point.xyz/point.w-source;
	vec3 v=d*inverse_radius;
	float pool=max(0.,1.-dot(v,v));
	float halo=max(0.,1.-length(UV-.5)*3.76)*(1.-smoothstep(.36,1.06,d.z));
	float spark=halo*halo;
	// Restrict the orange bounce to actual surfaces in reach of each flame.
	ALBEDO=(vec3(.556,.181,.039)*pool*pool*pool+vec3(.884,.263,.049)*spark*spark);
	ALPHA=intensity;
}
