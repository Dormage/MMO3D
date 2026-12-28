shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Split ground. UV.x is -1..1 across the crack, UV.y the distance from the blow.
// CUSTOM0 pushes each edge outwards as the crack opens.
uniform vec3 ember : source_color;
uniform vec3 hot : source_color;
uniform float front;
uniform float heat;
uniform float fade;

void vertex() {
	float open = smoothstep(UV.y-.02,UV.y+.16,front*1.18);
	VERTEX += CUSTOM0.xyz*open;
}

void fragment() {
	float d = abs(UV.x);
	// Broken lip, dark wall, molten floor.
	vec3 lip = vec3(.20,.13,.09);
	vec3 wall = vec3(.018,.010,.010);
	vec3 colour = mix(wall,lip,smoothstep(.70,.92,d));
	float pulse = .85+.15*sin(TIME*9.0-UV.y*14.0);
	float glow = (1.0-smoothstep(.10,.66,d))*heat*pulse*(1.0-.55*UV.y);
	colour += ember*glow*1.5+hot*pow(max(0.0,1.0-d*2.6),2.0)*heat*heat*pulse;
	ALBEDO = colour;
	ALPHA = fade*(1.0-smoothstep(.90,1.0,d)*.55)*step(UV.y,front*1.2);
}
