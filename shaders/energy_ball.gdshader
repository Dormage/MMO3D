shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_back, depth_draw_never, shadows_disabled;
// Aurora Ray's charged ball: a white heart inside churning plasma, laced with
// filaments. `outer` is the thin flickering shell around it.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform vec3 heart_hue = vec3(.75,.95,1.0);
uniform float outer;
uniform float power;
uniform float clock;
varying vec3 at;

float hash(vec3 p) { return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453); }
float noise(vec3 p) {
	vec3 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
		mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
}
void vertex() { at = VERTEX; }
void fragment() {
	float facing = clamp(dot(normalize(NORMAL),normalize(VIEW)),0.0,1.0);
	vec3 q = at*2.3+vec3(0.0,clock*2.4,clock*1.3);
	float warp = noise(q);
	float n = noise(at*3.6+warp*1.8-vec3(clock*2.1,0.0,clock*1.7));
	// Thin bright lines where the noise crosses its middle.
	float thread = pow(1.0-abs(n*2.0-1.0),9.0);
	vec3 plasma = mix(tone,edge,smoothstep(.25,.75,warp*.6+n*.4));
	if (outer < .5) {
		float heart = pow(facing,2.6)*(.8+.4*warp);
		vec3 c = plasma*(.42+.4*(1.0-facing))+edge*thread*.7+heart_hue*(heart*heart*.62+thread*.28);
		float soft = smoothstep(0.0,.22,facing);
		ALBEDO = c*power*soft;
		ALPHA = clamp(power*soft*.96,0.0,1.0);
	} else {
		float rim = smoothstep(0.0,.3,facing)*pow(1.0-facing,1.6);
		float veil = rim*(.18+.5*smoothstep(.45,.8,n))+thread*.55*smoothstep(0.0,.35,facing)*(1.0-facing*.5);
		ALBEDO = (plasma*.8*veil+edge*thread*.2*(1.0-facing))*power;
		ALPHA = clamp(veil*.45*power,0.0,1.0);
	}
}
