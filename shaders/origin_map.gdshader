shader_type canvas_item;
render_mode unshaded;

uniform sampler2D previous : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform sampler2D atlas : source_color, repeat_disable, filter_linear_mipmap;
uniform bool moving = false;
uniform sampler2D film : source_color, repeat_disable, filter_linear;
uniform sampler2D city : source_color, repeat_disable, filter_linear_mipmap;
uniform vec2 map_scale;
uniform vec2 city_scale;
uniform vec2 town;
uniform vec2 desert;
uniform vec2 highlight;
uniform vec2 destination;
uniform float reveal = 0.0;
uniform float journey = 0.0;

float light_at(vec2 uv, vec2 point) {
	return 1.0 - smoothstep(0.018, 0.235, length((uv - point) * vec2(1.6, 1.0)));
}

void fragment() {
	vec2 offset = UV - 0.5;
	float blur = sin(reveal * 3.14159);
	float flight = smoothstep(0.0, 1.0, journey);
	float blend = smoothstep(0.24, 0.89, journey);
	float haze = sin(blend * 3.14159);
	vec2 uv = mix(vec2(0.5), destination, flight) + offset * map_scale / (1.0 + flight * 2.4);
	// Continue the edge colours through a soft vignette on wide or tall screens.
	vec2 outside = max(abs(uv - 0.5) - 0.5, vec2(0.0));
	float edge = smoothstep(0.0, 0.09, length(outside));
	vec2 sample_uv = clamp(uv, 0.0, 1.0) - sign(uv - 0.5) * 0.065 * (1.0 - exp(-outside * 12.0));
	vec3 chart = textureLod(atlas, sample_uv, 4.0 * blur + 4.0 * haze + 5.0 * edge).rgb;
	vec2 pools = vec2(light_at(uv, town), light_at(uv, desert));
	float light = dot(pools, vec2(0.31) + highlight * 0.34);
	float gradient = smoothstep(0.0, 0.22, UV.y) * smoothstep(0.0, 0.16, 1.0 - UV.y);
	chart *= (vec3(0.48, 0.49, 0.56) * mix(0.22, 1.0, gradient) + light);
	chart = mix(chart, vec3(0.032, 0.024, 0.06), edge * 0.72);
	vec2 scene_uv = 0.5 + offset * city_scale * (0.91 + 0.09 * flight);
	vec3 scene = moving ? texture(film, scene_uv).rgb : textureLod(city, scene_uv, 4.5 * haze).rgb;
	scene *= 1.0 - 0.82 * dot(offset, offset);
	vec3 result = mix(chart, scene, blend) + vec3(0.12, 0.085, 0.038) * haze;
	if (reveal < 1.0) {
		result = mix(textureLod(previous, SCREEN_UV, 4.5 * blur).rgb, result, smoothstep(0.06, 1.0, reveal));
	}
	COLOR = vec4(result, 1.0);
}
