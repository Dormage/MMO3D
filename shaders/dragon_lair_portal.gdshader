shader_type spatial;
// Unshaded, self-lit vortex for the Black Dragon Lair's arrival portal. The
// mesh's UVs are a square projection of the disc, so rotating UV around the
// centre keeps every sample inside the texture and spins the swirl.
render_mode unshaded, cull_disabled;

uniform sampler2D portal_texture : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(0.72, 0.56, 1.0);
uniform float spin_speed = 0.20;
uniform float energy = 1.55;

void fragment() {
	vec2 p = UV - vec2(0.5);
	float radius = length(p);
	float angle = TIME * spin_speed + radius * 0.9;
	float cs = cos(angle);
	float sn = sin(angle);
	p = mat2(vec2(cs, -sn), vec2(sn, cs)) * p;
	vec3 c = texture(portal_texture, p + vec2(0.5)).rgb;
	float pulse = 0.90 + 0.10 * sin(TIME * 1.35 + radius * 5.0);
	ALBEDO = c * tint * energy * pulse;
}
