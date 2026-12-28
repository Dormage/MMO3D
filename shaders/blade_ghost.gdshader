shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled;
// Silhouette a sword leaves behind in the air.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float power;
void fragment() {
	float rim = pow(1.0-abs(dot(normalize(NORMAL),normalize(VIEW))),1.5);
	ALBEDO = mix(tone,edge,rim*.7+.25*COLOR.r);
	ALPHA = power*(.45+.55*rim)*(1.0-COLOR.g)*smoothstep(-.05,.35,UV.y);
}
