shader_type spatial;
render_mode cull_disabled;

uniform vec4 dye : source_color;
uniform float metal;
uniform float glow;
uniform vec3 motion;
uniform float rank = 1.0;
uniform vec4 edge : source_color;
varying vec2 cloth;

void vertex() {
	float t = clamp(0.121 - VERTEX.y, 0.0, 1.0);
	cloth = vec2(VERTEX.x,t);
	float phase = motion.z - t * 5.0 + VERTEX.x * 7.0;
	float bend = t * t;
	float lift = motion.y * (0.92 + 0.08 * sin(phase));
	VERTEX.z -= bend * (lift + 0.014 * sin(phase));
	VERTEX.y += bend * 0.64 * (lift * lift + motion.x * motion.x);
	VERTEX.x += bend * (motion.x + 0.018 * sin(phase + 1.5));
	NORMAL.y -= 2.0 * t * (lift * NORMAL.z - motion.x * NORMAL.x);
	NORMAL = normalize(NORMAL);
}

void fragment() {
	ALBEDO = dye.rgb;
	ROUGHNESS = 0.67 - metal * 0.55;
	METALLIC = metal;
	float wave = sin(18.0*cloth.x + motion.z*2.0);
	float seam = abs(cloth.y - 0.91 + 0.045*wave);
	float braid = 1.0-smoothstep(0.005,0.024,seam);
	float sweep = pow(0.5+0.5*cos(17.0*cloth.y - motion.z*2.0 + wave),6.0);
	// Interlocked diamonds run above the embroidered hem.
	float repeat_x = abs(fract(cloth.x * 9.0 + 0.5) - 0.5);
	float rune = abs(repeat_x + abs(cloth.y - 0.815)*6.0 - 0.36);
	float stitch = (1.0-smoothstep(0.035,0.10,rune)) * smoothstep(2.0,6.0,rank);
	float flare = (0.46 + motion.y) * rank / 6.0;
	EMISSION = dye.rgb * glow + edge.rgb * flare * (braid*2.4 + sweep*cloth.y*cloth.y + stitch*(1.4+wave));
#ifdef STEALTH
	ALPHA = 0.36;
#endif
}
