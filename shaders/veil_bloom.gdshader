shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// A flower drawn in light on the ground. `open` unfurls it petal by petal,
// `turn` rolls it with the caster and `burst` sends its outline racing out.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float open;
uniform float turn;
uniform float burst;
uniform float power;
uniform float shock = 1.0;
varying vec2 at;

float glow(float d, float w) {
	d /= w;
	return 1.0/(1.0+d*d);
}
void vertex() { at = VERTEX.xz; }

void fragment() {
	float r = length(at);
	float a = atan(at.x,at.y)-turn;
	// Petals appear in sequence around the ring.
	float cell = 6.283185/8.0;
	float index = floor(a/cell+.5);
	float local = a-index*cell;
	float order = mod(index,8.0)/8.0;
	float grown = smoothstep(order*.55,order*.55+.45,open);
	float size = .62*grown;
	float half_width = .34*sqrt(max(0.0,sin(3.14159*clamp(r/max(size,.001),0.0,1.0))));
	float outline = glow(abs(local)-half_width,.026/max(r,.2)*.5)*step(r,size)*smoothstep(.04,.14,r);
	float vein = glow(local*r,.007)*step(r,size*.86)*smoothstep(.08,.2,r);
	float fill = step(abs(local),half_width)*step(r,size)*(r/max(size,.001));
	float back = a+turn*1.7;
	float rim = glow(r-.7,.008)*smoothstep(.0,.3,open);
	float marks = glow(r-.755,.016)*smoothstep(.55,.9,cos(back*24.0))*smoothstep(.2,.7,open);
	// Shockwave with eight soft lobes and a thinner echo behind it.
	float wave = 1.0-pow(1.0-burst,2.2);
	float lobe = .07*pow(abs(cos(a*4.0)),1.5);
	float front = .14+.72*wave+lobe*wave;
	float ring = glow(r-front,.006+.006*wave)*step(.001,burst)*(1.0-smoothstep(.45,1.0,burst));
	float echo = glow(r-front*.82,.005)*step(.001,burst)*(1.0-smoothstep(.3,.8,burst));
	float wash = smoothstep(front-.34,front,r)*step(r,front)*step(.001,burst)*pow(1.0-burst,2.0);
	float sign_ = power*(1.0-smoothstep(.1,.75,burst));
	vec3 light = tone*sign_*(.62*outline+.25*vein+.13*fill+.45*rim)+edge*sign_*(marks*.5+outline*.10);
	light += shock*((tone*1.3+edge*.6)*ring*1.1+tone*(.6*echo+.32*wash));
	ALBEDO = light;
	ALPHA = 1.0-smoothstep(.93,1.0,r);
}
