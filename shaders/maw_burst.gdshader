shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// A golden sun stamped into the sand where the jaws close.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float age;
varying vec2 at;

void vertex() { at = VERTEX.xz; }
float glow(float d, float w) { d /= w; return 1.0/(1.0+d*d); }

void fragment() {
	float r = length(at);
	float a = atan(at.x,at.y);
	float grow = 1.0-pow(1.0-age,3.0);
	float fade = 1.0-smoothstep(.35,1.0,age);
	float front = .16+.74*grow;
	float ring = glow(r-front,.016+.012*(1.0-age));
	float echo = .6*glow(r-front*.74,.010);
	// Long and short rays, tapering outwards.
	float ray = abs(fract(a/6.283185*16.0)-.5)*2.0;
	float even = step(.5,fract(a/6.283185*8.0+.25));
	float len = front*mix(.70,.93,even);
	// Flame-shaped rays, widest near the middle and drawn out to a point.
	float u = clamp(r/max(len,.01),0.0,1.0);
	float girth = .75*(1.0-u)*smoothstep(.12,.4,u)+.02;
	float rays = smoothstep(1.0-girth,1.0-girth*.35,ray)*step(r,len)*smoothstep(.95,.6,u);
	float core = exp(-7.0*r*(1.0+2.0*age))*(1.0-age);
	// A darker scorch gives the gold something to shine against.
	float scorch = .55*smoothstep(front,front*.35,r)*fade;
	float light = (ring+.5*echo+.95*rays*(1.0-.5*age))*fade+core;
	ALBEDO = tone*.16*scorch+mix(tone,edge,clamp(ring+core,0.0,1.0))*light*1.35;
	ALPHA = clamp(scorch+.8*light,0.0,1.0)*(1.0-smoothstep(.93,1.0,r));
	ALBEDO *= 1.0-smoothstep(.93,1.0,r);
}
