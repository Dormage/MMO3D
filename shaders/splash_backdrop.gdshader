shader_type canvas_item;
render_mode unshaded;

// Use the height of the screen for the illustration. Narrow windows trim
// the scenery on either side. Wide windows continue the edge colours into
// a soft vignette without enlarging the title or cropping the foreground.
void fragment() {
	float ratio = (SCREEN_PIXEL_SIZE.y * TEXTURE_PIXEL_SIZE.x) /
	              (SCREEN_PIXEL_SIZE.x * TEXTURE_PIXEL_SIZE.y);
	vec2 uv = vec2((UV.x - 0.5) * ratio + 0.5, UV.y);
	float edge = abs(uv.x - 0.5) - 0.5;
	vec3 art;
	if (edge <= 0.0) {
		art = texture(TEXTURE, uv).rgb;
	} else {
		// Reflect only a narrow strip at each edge, never the logo.
		float fade = smoothstep(0.0, 0.15, edge);
		float inset = 0.09 * (1.0 - exp(-edge * 11.0));
		uv.x = uv.x < 0.0 ? inset : 1.0 - inset;
		vec2 radius = min(edge, 0.11) * vec2(0.46, 0.85);
		art = vec3(0.0);
		for (int i = 0; i < 16; ++i) {
			float angle = float(i) * 2.4;
			vec2 delta = vec2(cos(angle), sin(angle)) * sqrt(float(i) / 16.0);
			art += texture(TEXTURE, uv + delta * radius).rgb;
		}
		art = mix(art / 16.0, vec3(0.05, 0.035, 0.09), fade * 0.72);
	}
	COLOR = vec4(art, 1.0);
}
