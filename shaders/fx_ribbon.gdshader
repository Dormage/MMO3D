shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Strips built each frame. UV: along (0 is the leading end), across. UV2.x: 0 clean
// energy, 1 torn flame, 2 opaque cloth, 3 water.
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
void fragment() {
	float u = UV.x, v = abs(UV.y*2.0-1.0), kind = UV2.x;
	vec3 c = COLOR.rgb;
	if (kind < .5) {
		float core = 1.0-smoothstep(.08,.42,v);
		float glow = pow(1.0-v,1.7);
		ALBEDO = (mix(c,vec3(1.0),.35)*core*.7+c*glow*.9)*COLOR.a;
		ALPHA = clamp((core*.8+glow*.6)*COLOR.a,0.0,1.0);
	} else if (kind < 1.5) {
		float n = noise(vec2(u*5.0-TIME*7.0,UV.y*5.0+UV2.y))*.6+noise(vec2(u*13.0-TIME*13.0,UV.y*11.0))*.4;
		float body = smoothstep(.1+.65*u,.5+.5*u,n+.55*(1.0-v)-.1)*(1.0-v*v);
		float hot = pow(1.0-v,3.0)*(1.0-u);
		ALBEDO = (c*1.05+mix(c,vec3(1.0),.35)*hot*.5)*body*COLOR.a;
		ALPHA = clamp(body*.9*COLOR.a,0.0,1.0);
	} else if (kind < 2.5) {
		float weave = .82+.18*noise(vec2(u*70.0,UV.y*7.0+UV2.y));
		float fold = .62+.38*sin(u*31.0+UV.y*2.0);
		float hem = smoothstep(0.0,.12,1.0-v);
		ALBEDO = c*weave*(.95+.5*fold)*mix(.5,1.0,hem)*COLOR.a;
		ALPHA = COLOR.a*step(.08,1.0-v+noise(vec2(u*60.0,1.0))*.12);
	} else {
		float n = noise(vec2(u*6.0-TIME*4.0,UV.y*4.0+UV2.y));
		float foam = smoothstep(.55,.95,v+.35*n-.1)*(1.0-smoothstep(.93,1.0,v));
		float body = (.30+.35*n)*(1.0-smoothstep(.85,1.0,v));
		ALBEDO = (c*body*1.5+mix(c,vec3(1.0),.75)*foam)*COLOR.a;
		ALPHA = clamp((body+foam)*COLOR.a,0.0,1.0);
	}
}
