shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Dust combed into spiral arms on the ground under the tornado.
uniform vec3 dust : source_color;
uniform float power;
uniform float flow;
varying vec2 at;
void vertex() { at = VERTEX.xz; }
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p, float period) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	float x0 = mod(i.x,period), x1 = mod(i.x+1.0,period);
	return mix(mix(hash(vec2(x0,i.y)),hash(vec2(x1,i.y)),f.x),
		mix(hash(vec2(x0,i.y+1.0)),hash(vec2(x1,i.y+1.0)),f.x),f.y);
}
void fragment() {
	float r = length(at);
	float a = atan(at.y,at.x+.0001)/6.283185;
	// Drawn inwards: the middle runs ahead of the rim.
	float arm = a+flow*.9+.42*log(r+.08);
	float drift = noise(vec2(arm*9.0,r*5.0+flow),9.0);
	float fine = noise(vec2(arm*26.0,r*9.0-flow),26.0);
	float streak = smoothstep(.35,.85,.65*drift+.35*fine);
	float mask = smoothstep(.04,.26,r)*(1.0-smoothstep(.45,1.0,r));
	ALBEDO = dust*mix(.7,1.25,streak);
	ALPHA = power*mask*(.10+.62*streak);
}
