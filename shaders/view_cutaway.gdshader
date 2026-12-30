shader_type spatial;
render_mode unshaded, fog_disabled, shadows_disabled, cull_disabled, depth_draw_never;

#include "res://shaders/depth_compat.gdshaderinc"

uniform sampler2D foreground_depth : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler2D revealed : source_color, filter_linear, repeat_disable;
uniform vec2 center;
uniform vec2 extent;
uniform float cut_depth;
uniform float hero_depth;
uniform vec4 speakers[64];
uniform int speaker_count;
uniform bool overlap;
uniform sampler2D hero_mask : filter_linear, repeat_disable;
uniform float outline_step;

void vertex() {
	vec2 uv = center + (UV - 0.5) * extent;
	POSITION = vec4(uv*2.0-1.0, 1.0, 1.0);
}

void fragment() {
	float depth = texture(foreground_depth, SCREEN_UV).r;
	vec4 view = INV_PROJECTION_MATRIX * vec4(depth_to_ndc(SCREEN_UV, depth), 1.0);
	float ahead = cut_depth + view.z / view.w;
	// Blend once regardless of how many roofs, leaves or walls overlap.
	float radius = length(UV*2.0-1.0);
	float reveal = 1.0 - smoothstep(.50, 1.0, radius);
	ALBEDO = texture(revealed,UV).rgb;
	ALPHA = .97 * reveal * smoothstep(.0,.32,ahead);
	float gap = hero_depth + view.z / view.w;
	if (speaker_count > 0 && gap > 0.48) {
		vec3 world = (INV_VIEW_MATRIX * vec4(view.xyz / view.w, 1.0)).xyz;
		bool on_speaker = false;
		for (int i = 0; i < speaker_count; i++) {
			vec3 relative = world - speakers[i].xyz;
			float radius_m = speakers[i].w;
			if (relative.y > -0.05 && relative.y < 2.65 && dot(relative.xz, relative.xz) < radius_m * radius_m) {
				on_speaker = true;
				break;
			}
		}
		if (!overlap && on_speaker) {
			ALPHA = 0.0;
		} else if (overlap) {
			// Trace the animated body only where it passes behind the speaker.
			vec2 dx = vec2(outline_step, 0.0);
			vec2 dy = dx.yx;
			float body = texture(hero_mask, UV).a;
			float inner = min(min(texture(hero_mask,UV+dx).a, texture(hero_mask,UV-dx).a),
			                  min(texture(hero_mask,UV+dy).a, texture(hero_mask,UV-dy).a));
			float rim = smoothstep(0.0, 0.8, body - inner);
			vec3 gold = mix(vec3(0.98,0.54,0.12),vec3(1.6,1.17,0.48),rim);
			float opacity = (0.17 * body + 0.8 * rim) * smoothstep(0.48,0.78,gap);
			if (on_speaker || ahead <= 0.0) {
				ALBEDO = gold;
				ALPHA = opacity;
			} else {
				ALBEDO = mix(ALBEDO, gold, opacity);
			}
		}
	}
}
