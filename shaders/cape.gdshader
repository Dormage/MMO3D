shader_type spatial;
render_mode cull_disabled;

uniform vec4 dye : source_color;
uniform float metal;
uniform float glow;
uniform vec3 motion;
uniform vec2 curl; // the middle of the cloth, ahead of or behind the hem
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
	float belly = 4.0 * t * (1.0 - t) * t;
	VERTEX.x += belly * curl.x;
	VERTEX.z -= belly * max(curl.y,-lift * 0.5);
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
#ifndef STEALTH
	if (rank >= 4.) {
		// Moving chevrons and a diamond crest embroidered in cloth space.
		float x = abs(cloth.x);
		float y = cloth.y;
		float chevron = y+x*0.96;
		float sweep_up = pow(0.5+0.5*cos(chevron*13.0+TIME*4.0),5.);
		float diamond = abs(x*1.6+abs(y-0.44)-0.248);
		float crest = 1.-smoothstep(0.009,0.025,diamond);
		float chevrons = 1.-smoothstep(0.007,0.021,min(abs(chevron-0.69),abs(chevron-0.757)));
		float pulse = rank >= 5. ? 0.75+0.25*sin(TIME*4.8) : 0.55;
		vec3 hue = rank >= 6. ? mix(vec3(0.32,0.14,1.),vec3(0.15,0.54,1.),sweep_up) : edge.rgb;
		EMISSION += hue * (rank-3.) * (0.17 + 0.37*pulse) * (crest + chevrons*0.72 + sweep_up*y*0.36);
		EMISSION += edge.rgb * (rank-3.) * pulse * (braid + stitch*0.64);
	}
#else
	EMISSION = vec3(0.);
	ALPHA = 0.36;
#endif
}
