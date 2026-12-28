shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Purple madness wrapped around a body: flames that climb, twist and tear.
// UV.y runs from the ground (0) to the tip (1), UV.x around the body.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float power;
uniform float clock;
uniform float seed;
uniform float sink; // 1: drained into the ground

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
// Wraps around the body: x repeats every `wrap` cells.
float noise(vec2 p, float wrap) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	float a = mod(i.x,wrap), b = mod(i.x+1.0,wrap);
	return mix(mix(hash(vec2(a,i.y)),hash(vec2(b,i.y)),f.x),mix(hash(vec2(a,i.y+1.0)),hash(vec2(b,i.y+1.0)),f.x),f.y);
}
void vertex() {
	float a = UV.x*6.28318;
	float sway = sin(UV.y*7.0-clock*11.0+a*2.0+seed)*.07+sin(UV.y*15.0-clock*23.0+a*3.0)*.03;
	VERTEX.xz *= 1.0+sway*(1.0+UV.y)+sink*(1.0-UV.y)*1.1;
	VERTEX.xz += vec2(sin(clock*9.0+UV.y*4.0),cos(clock*7.0+UV.y*5.0))*.09*UV.y*UV.y;
	VERTEX.y *= 1.0-.92*sink;
}
void fragment() {
	float v = UV.y;
	float climb = clock*(2.6-4.4*sink);
	float twist = UV.x+v*.35-clock*.25;
	float warp = noise(vec2(twist*6.0,v*3.0-climb+seed),6.0);
	float n = noise(vec2(twist*12.0+warp*1.6,v*5.5-climb*1.7),12.0)*.65+noise(vec2(twist*24.0,v*12.0-climb*2.6),24.0)*.35;
	float flame = smoothstep(.22+.55*v,.62+.45*v,n+.22*(1.0-v));
	float thread = pow(1.0-abs(n*2.0-1.0),10.0);
	float rim = pow(1.0-abs(dot(normalize(NORMAL),normalize(VIEW))),1.5);
	float ends = smoothstep(0.0,.06,v)*(1.0-smoothstep(.72,1.0,v));
	float veil = (flame*(.22+.62*rim)+thread*(.18+.35*rim))*ends*power;
	vec3 hue = mix(tone,edge,smoothstep(.35,.75,warp));
	ALBEDO = (hue*(.95+.5*thread)+edge*thread*.35)*veil;
	ALPHA = clamp(veil*.62,0.0,1.0);
}
