shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
// Conjured steel. UV is the position on the blade, COLOR.r the hilt, COLOR.g the edge.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float form;  // 0 nothing, 1 fully grown from hilt to tip
uniform float melt;  // 0 whole, 1 dissolved
uniform float clock;
varying vec3 face;

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
void vertex() { face = NORMAL; }

void fragment() {
	vec2 at = UV*vec2(1.0,2.05);
	float grain = noise(at*vec2(22.0,13.0));
	float y = UV.y+.18;
	float front = form*1.32-y-.10*grain;
	float hole = grain*.75+.25*noise(at*41.0)-melt*1.12;
	if (front < 0.0 || hole < 0.0) discard;
	float facet = .55+.45*abs(dot(normalize(face),normalize(vec3(.4,.35,.85))));
	// Venom creeping along the fuller, brightest at the cutting edges.
	float vein = smoothstep(.52,.8,noise(vec2(at.x*17.0,at.y*6.0-clock*3.0)));
	vec3 steel = mix(tone*.34,tone*.95,COLOR.g*COLOR.g)*facet;
	steel = mix(steel,vec3(.028,.05,.018)*facet*2.0,COLOR.r);
	vec3 light = tone*vein*(.75-.35*COLOR.r)+edge*pow(COLOR.g,3.5)*1.0*(1.0-COLOR.r);
	float burn = (1.0-smoothstep(0.0,.12,front))*step(form,.999)+(1.0-smoothstep(0.0,.14,hole))*step(.001,melt);
	ALBEDO = steel+light+(edge*1.4+tone)*min(burn,1.0);
}
