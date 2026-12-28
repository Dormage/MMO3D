shader_type spatial;
render_mode cull_disabled;
// Sword grown out of crystal. COLOR.r is the facet's shade, COLOR.g the metal hilt,
// UV.y the height along the blade (0 grip, 1 tip).
uniform vec3 deep : source_color = vec3(.20,.0,.02);
uniform vec3 ruby : source_color = vec3(.74,.0,.13);
uniform vec3 glint : source_color = vec3(1.0,.20,.32);
uniform float form;  // 0 nothing, 1 grown to the tip
uniform float melt;  // 1 gone
uniform float heat;  // extra light while it cuts
uniform float clock;

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }

void fragment() {
	// It grows and breaks up in angular chips.
	vec2 at = vec2(UV.x*7.0+UV.y*3.0,UV.y*17.0-UV.x*4.0);
	float chip = hash(floor(at));
	float front = form*1.35-(UV.y+.2)-.12*chip;
	if (front < 0.0 || chip < melt*1.04-.02) discard;
	vec3 n = normalize(NORMAL);
	float facing = abs(dot(n,normalize(VIEW)));
	float rim = pow(1.0-facing,2.5);
	vec3 stone = mix(deep,ruby,COLOR.r);
	// A slow light wandering inside the crystal.
	float inner = pow(.5+.5*sin(UV.y*9.0-clock*7.0+COLOR.r*5.0),4.0);
	float fresh = (1.0-smoothstep(0.0,.16,front))*step(form,.999)+smoothstep(.0,.3,melt)*.5;
	ALBEDO = mix(stone,vec3(.55,.27,.10),COLOR.g);
	METALLIC = .7*COLOR.g;
	ROUGHNESS = mix(.12,.35,COLOR.g);
	SPECULAR = .6;
	EMISSION = (1.0-COLOR.g)*(ruby*(.10+.30*inner*COLOR.r+.22*heat)+glint*rim*(.35+.3*heat))+glint*fresh*.9;
}
