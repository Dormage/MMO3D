shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Venom bursting over the ground: a ragged pool that boils away behind a ring.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float age;
varying vec2 at;
void vertex() { at = VERTEX.xz; }

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float bubbles(vec2 p, float t) {
	vec2 cell = floor(p);
	float light = 0.0;
	for (int y = -1; y < 2; y++) for (int x = -1; x < 2; x++) {
		vec2 c = cell+vec2(float(x),float(y));
		float h = hash(c);
		float grow = fract(h*7.0+t*1.6);
		float d = length(p-c-vec2(hash(c+3.1),hash(c+7.7))*.7-.15);
		light += (1.0-smoothstep(.0,.07,abs(d-.34*grow)))*(1.0-grow);
	}
	return light;
}
void fragment() {
	float r = length(at);
	float a = atan(at.x,at.y);
	float out_ = 1.0-pow(1.0-age,3.0);
	float ragged = .08*sin(a*5.0+1.3)+.045*sin(a*9.0)+.02*sin(a*14.0+2.0);
	float rim = (.24+.52*out_)*(1.0+ragged);
	float fade = 1.0-smoothstep(.3,1.0,age);
	float pool = 1.0-smoothstep(rim-.05,rim,r);
	float lip = exp(-pow((r-rim+.03)/.03,2.0));
	float boil = bubbles(at*9.0,age)*pool;
	float ring = exp(-pow((r-.95*out_)/(.018+.02*(1.0-age)),2.0))*pow(1.0-age,1.3);
	vec3 light = tone*(.20*pool+.75*lip+.8*boil)*fade+(tone+edge*.7)*ring;
	light += edge*exp(-7.0*r)*pow(1.0-age,3.0);
	float inside = 1.0-smoothstep(.94,1.0,r);
	ALBEDO = light*inside;
	ALPHA = clamp((.6*pool+.2*lip)*fade+.5*ring,0.0,1.0)*inside;
}
