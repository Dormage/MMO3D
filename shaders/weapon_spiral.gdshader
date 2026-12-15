shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec4 tint : source_color;
uniform float span;
uniform float start;
uniform float phase;
uniform float radius;

void vertex() {
	float t = UV.y;
	float width = (UV.x - 0.5) * 0.064;
	float swirl = phase + t * 9.5 - TIME * 3.5 + 0.25 * sin(t * 19.0 - TIME * 6.0);
	float r = radius * (0.50 + 0.50 * sin(t * PI)) + width;
	VERTEX = vec3(cos(swirl) * r, start + t * span, sin(swirl) * r);
}

void fragment() {
	float core = max(0.0, 1.0 - abs(UV.x * 2.0 - 1.0));
	float streak = smoothstep(-0.65, 0.8, cos(UV.y * 8.0 - TIME * 4.25 + phase));
	ALBEDO = tint.rgb + vec3(1.0, 0.8, 0.48) * pow(core, 10.0) * 0.85;
	ALPHA = (0.22 + 0.78 * streak) * sin(PI * UV.y) * pow(core, 2.0);
}
