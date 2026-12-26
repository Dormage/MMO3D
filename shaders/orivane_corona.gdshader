shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform float charge;
uniform float release_phase;
float stroke(float d,float w) {
	return 1. - smoothstep(w,w + max(fwidth(d),.002),abs(d));
}
void fragment() {
	// The existing strike plane is scaled so .89 is the exact damage boundary.
	vec2 p = (UV*2.-1.)/.89;
	float r = length(p);
	float a = atan(p.y,p.x+.00001);
	float t = release_phase;
	float wing = abs(cos(6.*a));
	float edge = stroke(r-1.,.006);
	float rays = .5+.5*cos(24.*a);
	float teeth = stroke(r-.966+.044*rays,.003);
	float gather = smoothstep(.02,.85,charge);
	float petal = stroke(r-.31-.55*wing,.003)*gather;
	float front = 1.-pow(1.-t,1.9);
	float shock = (1.-smoothstep(.0,.14,abs(r-front)))*smoothstep(0.,.07,t);
	float fissure = stroke(sin(12.*a+.33*sin(31.*r+6.*a)+.15*cos(79.*r)),.027);
	float split = fissure * smoothstep(.05,.4,t) * (1.-smoothstep(front,front+.10,r));
	float heat = .03 + .055*gather + .085*pow(charge,8.) + .16*shock;
	vec3 fire = vec3(1.,.32,.035);
	vec3 ice = vec3(.13,1.,.91);
	vec3 tone = mix(fire,ice,smoothstep(.04,.31,t));
	ALBEDO = tone*(heat+edge*1.65+teeth*.58+petal*.35) + vec3(.39,.25,.075)*shock + vec3(.55,.28,.09)*split;
	ALPHA = (1.-smoothstep(1.01,1.023,r)) * (1.-smoothstep(.44,1.,t)) * smoothstep(0.,.065,charge);
}
