shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Wind flattened against the ground: a hard front with streaks torn off behind it.
uniform vec3 tone : source_color;
uniform vec3 hot : source_color;
uniform float age;
varying vec2 at;
void vertex() { at = VERTEX.xz; }
float hash(float n) { return fract(sin(n*91.7)*4375.5); }
void fragment() {
	float r = length(at);
	float a = atan(at.x,at.y)/6.283185+.5;
	float out_ = 1.0-pow(1.0-age,3.2);
	float front = .10+.84*out_;
	float fade = pow(1.0-age,1.5);
	float edge = exp(-pow((r-front)/(.012+.03*(1.0-age)),2.0));
	float second = .5*exp(-pow((r-front*.70)/.022,2.0));
	// Each lane of wind has its own length and speed.
	float lane = floor(a*46.0);
	float across = abs(fract(a*46.0)-.5)*2.0;
	float seed = hash(lane);
	float head = front*(.72+.28*seed);
	float tail = head-(.12+.30*seed)*(1.0-.4*age);
	float wind = smoothstep(tail,head,r)*step(r,head)*(1.0-smoothstep(.25,.8,across))*step(.3,seed);
	float mark = exp(-9.0*r)*pow(1.0-age,3.0);
	float light = (edge+second+.75*wind)*fade;
	ALBEDO = tone*light+hot*mark*1.6;
	ALPHA = clamp(.62*light+.5*mark,0.0,1.0)*(1.0-smoothstep(.95,1.0,r));
	ALBEDO *= 1.0-smoothstep(.95,1.0,r);
}
