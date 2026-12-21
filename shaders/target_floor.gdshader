shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform vec4 tint : source_color;
uniform bool fighting;
uniform bool selected;
void fragment() {
	float r = length(UV - vec2(0.5))*2.0;
	float aa = max(fwidth(r),0.002);
	float rim = 1.0-smoothstep(0.012,0.012+aa,abs(r-0.94));
	ALBEDO = tint.rgb;
	ALPHA = max(rim*(selected ? 0.94 : 0.52), fighting && r<0.94 ? 0.14 : 0.0);
}
