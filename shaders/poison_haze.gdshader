shader_type spatial;
render_mode unshaded, blend_add, fog_disabled, depth_draw_never, depth_test_disabled, cull_disabled;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform vec4 tint : source_color;
uniform float strength;
varying vec3 center;
varying vec3 plume;
varying float fade;
varying float visibility;

void vertex() {
	center = (VIEW_MATRIX * MODEL_MATRIX)[3].xyz;
	float seed = fract(dot(MODEL_MATRIX[3].xz, vec2(0.137,0.313)));
	float age = fract(TIME * (0.13 + 0.06 * seed) + seed);
	vec3 drift = vec3(sin(TIME*0.49 + seed*6.28)*0.84, 0.16 + age*2.35, 0.0);
	plume = (mat3(VIEW_MATRIX)*drift);
	fade = sin(age*3.14159);
	visibility = 1.0 - smoothstep(32.0,45.0,length(center));

	POSITION = PROJECTION_MATRIX * vec4(center + vec3(VERTEX.xy*step(0.001,visibility),0.0),1.0);
}

void fragment() {
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV,texture(depth_tex,SCREEN_UV).r),1.0);
	vec3 delta = view.xyz/view.w - center;
	// Distance to opaque geometry, not the transparent water sheet.
	float spill = max(0.0,1.0-dot(delta,delta)/26.0);
	vec2 q = ((UV-0.5)*vec2(11.0,-11.0)-plume.xy)*vec2(0.32,0.56);
	float noise = texture(vapor,q*0.35+vec2(0.0,TIME*0.045)).r;
	float mask = max(0.0,1.0-dot(q,q));
	float veil = fade*mask*mask*smoothstep(0.18,0.78,noise)*smoothstep(0.0,0.95,plume.z-delta.z);
	ALBEDO = strength*(tint.rgb*0.074*spill*spill + vec3(0.64,1.0,0.34)*veil*0.47);
	ALPHA = visibility;
}
