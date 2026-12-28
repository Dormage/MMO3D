shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never, shadows_disabled;
// Light climbing a body. UV2.x runs from the tail (0) to the head (1).
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float front;  // how far the light has climbed
uniform float power;
uniform float clock;

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
void vertex() { VERTEX += NORMAL*.012; }

void fragment() {
	float s = UV2.x;
	float lit = 1.0-smoothstep(front-.03,front+.01,s);
	float head = exp(-pow((s-front)/.045,2.0));
	// Pulses keep running up through the part that is already charged.
	float pulse = pow(.5+.5*sin(s*38.0-clock*34.0),4.0);
	float crackle = step(.80,hash(floor(vec2(s*70.0,UV.x*24.0+UV.y*17.0))+floor(clock*22.0)));
	float rim = pow(1.0-abs(dot(normalize(NORMAL),normalize(VIEW))),2.0);
	vec3 light = tone*(.07+.20*pulse+.22*rim+.28*crackle)*lit+mix(tone,edge,.35)*head*.8;
	ALBEDO = light*power;
}
