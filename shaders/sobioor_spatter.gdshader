shader_type spatial;
render_mode unshaded, cull_disabled;
varying float heat;

// Per-vent phase, drop velocity and ballistic flight. Submerge between eruptions.
void vertex() {
	float t=fract(TIME*INSTANCE_CUSTOM.w+INSTANCE_CUSTOM.x);
	float life=clamp(t*2.7,0.,1.);
	float arc=4.*life*(1.-life);
	heat=1.-life;
	VERTEX*=.35+.75*heat;
	VERTEX.y+=arc*INSTANCE_CUSTOM.z-.23;
	VERTEX.xz+=vec2(cos(INSTANCE_CUSTOM.y),sin(INSTANCE_CUSTOM.y))*(.09+life*1.52);
}

void fragment() {
	ALBEDO=mix(vec3(.454,.047,.006),vec3(1.93,1.04,.172),heat);
}
