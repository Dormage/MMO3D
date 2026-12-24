shader_type spatial;
render_mode depth_draw_never, shadows_disabled;

// Shared alpha pass for ordinary textured meshes and metal equipment.
uniform sampler2D art : source_color, hint_default_white;
uniform vec4 tint : source_color = vec4(1.0);
uniform bool vertex_tint = false;

void fragment() {
	vec4 pixel = texture(art, UV) * tint;
	if (vertex_tint) {
		pixel *= COLOR;
	}
	ALBEDO = pixel.rgb;
	ALPHA = pixel.a * 0.36;
}
