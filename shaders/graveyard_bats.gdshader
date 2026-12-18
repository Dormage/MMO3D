shader_type spatial;
render_mode cull_disabled, unshaded;
void vertex() {
	// Each bat banks into a slightly different orbit, alternating glides
	// with quick strokes. The wingtips lag behind the wrists.
	float seed=INSTANCE_CUSTOM.x;
	float t=TIME*(.46+.16*seed)+seed*6.283;
	float flap=sin(TIME*19.+seed*21.-abs(VERTEX.x)*2.1);
	float glide=smoothstep(-.4,.74,sin(TIME*1.67+seed*23.));
	float lift=.19+flap*(.57-.54*glide);
	float angle=sign(VERTEX.x)*lift-.29+.19*cos(t*3.);
	VERTEX.xy=mat2(vec2(cos(angle),sin(angle)),vec2(-sin(angle),cos(angle)))*VERTEX.xy;
	VERTEX.xz=mat2(vec2(cos(t),sin(t)),vec2(sin(t),-cos(t)))*VERTEX.xz;
	VERTEX.xz+=vec2(cos(t),sin(t))*(INSTANCE_CUSTOM.y+.52*sin(2.*t));
	VERTEX.y+=sin(t*3.1)*.52+.08*flap*(1.-glide);
}
void fragment() {
	ALBEDO=vec3(.045,.037,.081)+vec3(.07,.016,.027)*smoothstep(.26,.65,abs(UV.x));
}
