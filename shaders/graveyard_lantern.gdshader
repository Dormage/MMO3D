shader_type spatial;
render_mode unshaded, blend_add, fog_disabled, depth_draw_never, depth_test_disabled, cull_disabled;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform vec3 tint = vec3(1.,.38,.085);
varying vec3 lamp;
varying float energy;

void vertex() {
	lamp = (VIEW_MATRIX * MODEL_MATRIX)[3].xyz;
	float phase = MODEL_MATRIX[3].x * 1.65 + MODEL_MATRIX[3].z;
	float flicker = 0.94 + 0.046*sin(3.1*TIME+phase) + 0.022*sin(7.7*TIME+phase);
	energy = flicker * (1.0 - smoothstep(30.0,46.0,length(lamp)));
	POSITION = PROJECTION_MATRIX * vec4(lamp+vec3(VERTEX.xy*step(.001,energy),0.0),1.0);
}

void fragment() {
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV,texture(depth_tex,SCREEN_UV).r),1.0);
	vec3 delta = view.xyz/view.w - lamp;
	float pool = max(0.0,1.0-dot(delta,delta)/11.5);
	vec2 offset = UV-.5;
	float halo = max(0.0,1.0-dot(offset,offset)*22.0);
	// Fade the halo behind nearby masonry, but still light the lantern casing.
	halo *= 1.0-smoothstep(.32,.68,delta.z);
	ALBEDO = tint*(.39*pool*pool+.55*halo*halo*halo);
	ALPHA = energy;
}
