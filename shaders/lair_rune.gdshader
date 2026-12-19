shader_type spatial;
render_mode blend_mix, cull_disabled;

// Carved rune inlay.  The lines have almost no diffuse response; almost all of
// their read is emissive.  A slow ripple travels out from the arena centre and
// a second, slower throb keeps individual glyphs from pulsing in lockstep.

uniform vec3 tint = vec3(0.28, 0.06, 1.0);
uniform float energy = 0.92;
uniform float wave_speed = 0.78;
uniform float throb_speed = 0.52;
uniform float throb_amount = 0.12;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float r = length(world_pos.xz);
	float wave = 0.5 + 0.5 * sin(r * 0.38 - TIME * wave_speed
		+ world_pos.y * 0.35 + sin(world_pos.x * 0.11) * 0.7);
	float throb = 0.5 + 0.5 * sin(TIME * throb_speed + world_pos.x * 0.17
		+ world_pos.z * 0.13);
	float amount = 0.78 + 0.16 * wave + throb_amount * (throb - 0.5);
	ALBEDO = tint * 0.035;
	// Carved inlay, not polished metal.  A low roughness made the strong room
	// fill pin a white specular blob on whichever rune faced the light; matte
	// keeps every glyph the same readable blue-violet.
	ROUGHNESS = 0.86;
	METALLIC = 0.0;
	SPECULAR = 0.0;
	EMISSION = tint * energy * amount;
}
