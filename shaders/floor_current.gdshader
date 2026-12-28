shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Lightning spreading over the ground. UV.x is -1..1 across a branch, UV.y the
// distance from the bite. CUSTOM0.xyz pushes the edges out, CUSTOM0.w is the
// branch's seed, COLOR.r its generation (0 trunk, 1 finest twig).
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float front;
uniform float power;
uniform float clock;
varying flat float seed;

float hash(float n) { return fract(sin(n*91.345)*47453.5453); }
void vertex() {
	seed = CUSTOM0.w;
	VERTEX += CUSTOM0.xyz*(.55+.45*smoothstep(UV.y-.05,UV.y+.1,front));
}
void fragment() {
	float d = abs(UV.x);
	float beat = floor(clock*24.0);
	// Twigs blink out often, trunks rarely, more and more as the charge drains.
	float gate = step(hash(seed*3.7+beat),mix(1.0,.42,COLOR.r)*(.35+.75*power));
	float surge = .65+.35*sin(clock*46.0-UV.y*22.0+seed*6.0);
	float lead = exp(-pow((UV.y-front)/.10,2.0));
	float on = step(UV.y,front)*(gate*surge*power+lead);
	float core = 1.0-smoothstep(.10,.34,d);
	float glow = pow(1.0-d,2.2);
	vec3 hue = mix(tone,edge,COLOR.r*.75);
	ALBEDO = (mix(hue,vec3(1.0),.6)*core+hue*glow*.8)*on;
	ALPHA = clamp((core+glow*.75)*on,0.0,1.0);
}
