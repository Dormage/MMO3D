shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add;
uniform float phase;

void fragment() {
	// Two intertwined streams wrap around the projectile's tapered wake.
	float x = UV.x*TAU;
	float t = 1.-UV.y;
	float a = x*3.+t*11.-phase*24.;
	float wave = sin(a+.57*sin(x*5.-phase*12.+t*4.))*.5+.5;
	float rib = smoothstep(.72,.99,wave);
	float crest = smoothstep(.8,1.,cos(x*4.-t*15.+phase*17.));
	ALBEDO = mix(vec3(.92,.059,.009),vec3(1.,.58,.12),rib)+vec3(1.,.78,.42)*crest;
	ALPHA = (.12+.58*rib+.18*crest)*smoothstep(.0,.24,t);
}
