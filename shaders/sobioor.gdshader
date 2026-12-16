shader_type spatial;
render_mode unshaded;
uniform vec3 tint : source_color;
varying vec2 arc;
void vertex() {
	arc = VERTEX.xz;
}
void fragment() {
	float theta = atan(arc.y,arc.x);
	float pulse = pow(0.5 + 0.5*cos(5.0*theta - TIME*2.0), 6.0);
	ALBEDO = tint * (0.32 + pulse*2.8);
}
