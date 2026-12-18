shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
uniform sampler2D grain : filter_linear_mipmap, repeat_enable;
uniform sampler2D field : filter_linear_mipmap, repeat_disable;
uniform sampler2D vapor : filter_linear_mipmap, repeat_enable;
uniform vec4 water_color : source_color;
uniform vec4 water_glow_color : source_color;
uniform float water_glow_strength;
uniform float water_bubble_strength;
uniform float water_bubble_scale;
uniform float water_bubble_density;
uniform float water_bubble_speed;
varying vec3 w;

void vertex() {
	w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// Keep each expanding ring inside its cell so no neighbour sampling is needed.
float bubbles(vec2 pos) {
	vec2 cell = pos / max(water_bubble_scale, 0.1);
	vec3 seed = fract(floor(cell).xyx * vec3(0.1031, 0.1030, 0.0973));
	seed += dot(seed, seed.yzx + 33.33);
	seed = fract((seed.xxy + seed.yzz) * seed.zyx);
	float phase = fract(TIME * water_bubble_speed * (0.8 + seed.x * 0.5) + seed.y);
	float d = length(fract(cell) - mix(vec2(0.26), vec2(0.74), seed.xy));
	float radius = 0.018 + 0.048 * phase + 0.15 * smoothstep(0.68, 1.0, phase);
	float aa = max(fwidth(d), 0.006);
	float ring = 1.0 - smoothstep(0.006, 0.012 + aa, abs(d - radius));
	float dome = (1.0 - smoothstep(0.0, radius, d)) * (1.0 - smoothstep(0.62, 0.72, phase));
	return (ring + dome) * step(seed.z, water_bubble_density)
			* smoothstep(0.0, 0.2, phase) * (1.0 - smoothstep(0.72, 1.0, phase));
}

void fragment() {
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV, texture(depth_tex, SCREEN_UV).r), 1.0);
	float depth = max(0.0, VERTEX.z - view.z / view.w);
	vec2 p = w.xz;
	vec2 drift = texture(vapor,p*.057+TIME*vec2(.007,-.009)).rg-.5;
	float v = texture(vapor,p*.095+drift*.29-TIME*vec2(.004,.012)).r;
	float r = texture(vapor,p.yx*.25+drift*.14+TIME*.008).r;
	float veins = texture(grain,p*.084+drift*.12+TIME*.004).b;
	float distance_in = (texture(field,(p+128.)/256.).g-.51)*11.;
	float band = min(depth*1.6,distance_in)+.46*(r-.5);
	float fringe = 1.-smoothstep(.06,1.56,abs(band));
	float rim = 1.-smoothstep(.03,.16,abs(band-.22));
	float wave = sin(11.*band-TIME*1.9+r*2.);
	float eddy = smoothstep(.34,.84,v*.65+r*.35);
	float foam = water_bubble_strength*bubbles(p);
	vec3 glow=water_glow_color.rgb*water_glow_strength;
	vec3 deep=vec3(.006,.049,.048)+water_color.rgb*(.43+.75*v);
	vec3 current=mix(deep,glow*vec3(.56,.64,.41),eddy*.87);
	current+=glow*(veins*(.08+eddy*.5)+fringe*(.21+.068*wave));
	ALBEDO=current+(glow+vec3(.27,.16,.047))*(rim*.47+foam*.84);
	ALPHA=.94;
}
