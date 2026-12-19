shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled, fog_disabled, cull_back;

// Soft contact shadow decal.  Monoliths, crystal plinths and hoards do not
// cast into the key light's shadow map (doing so combed the whole floor), so
// these grounded pools give them scale and contact without another light.

uniform vec4 tint : source_color = vec4(0.008, 0.006, 0.020, 1.0);
uniform float opacity = 0.38;
uniform float falloff = 1.65;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = 1.0 - smoothstep(0.12, 1.0, r);
	ALBEDO = tint.rgb;
	ALPHA = opacity * pow(a, falloff);
}
