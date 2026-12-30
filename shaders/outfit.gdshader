shader_type spatial;
uniform sampler2D costume : source_color;
uniform vec4 torso : source_color;
uniform vec4 legs : source_color;
uniform vec4 boots : source_color;
uniform vec4 chest_edge : source_color;
uniform vec4 legs_edge : source_color;
uniform vec4 boots_edge : source_color;
uniform float chest_tier;
uniform float legs_tier;
uniform float boots_tier;
uniform float chest_metal;
uniform float legs_metal;
uniform float boots_metal;

float band(float x, float center, float width) {
	return 1.0 - smoothstep(width, width + max(0.001, fwidth(x)), abs(x - center));
}

void fragment() {
	vec3 original = texture(costume, UV).rgb;
	float x = abs(UV2.x);
	float y = UV2.y;
	float m = chest_metal;
	float tier = chest_tier;
	vec4 dye = torso;
	vec3 edge = chest_edge.rgb;
	// Rest-space coordinates keep the grain and links pinned while limbs bend.
	vec2 fabric = UV2;
	vec2 footprint = fwidth(fabric);
	float fine = 1.0 - smoothstep(.003,.019,max(footprint.x,footprint.y));
	float line = 0.0;
	float shadow = 1.0;
	if (y < 0.39) {
		dye = boots;
		edge = boots_edge.rgb;
		m = boots_metal;
		tier = boots_tier;
		line = max(band(y, 0.364, 0.012), band(y, 0.149, 0.008));
		shadow = y < 0.053 ? 0.12 : 1.0;
		if (tier >= 3. && y < .15) {
			float ankle = y + .33*abs(x-.198);
			line = max(line,band(ankle,.111,.007));
			if (tier >= 5.) line = max(line,band(ankle,.088,.003));
			if (m > .25 && ankle < .11 && y >= .053) {
				dye.rgb = mix(dye.rgb,edge,.32);
				m = .64;
			}
		}
	} else if (y < 0.806) {
		dye = legs;
		edge = legs_edge.rgb;
		m = legs_metal;
		tier = legs_tier;
		line = band(y, 0.435, 0.007);
		if (tier == 2.) line = max(line, band(y, 0.686 - x * 0.3, 0.006));
		shadow = y < 0.45 ? 0.56 : 1.0;
	} else {
		float collar = y - min(x, 0.18) * 0.76;
		line = band(collar, 1.083, 0.009);
		if (tier >= 3.) line = max(line,band(collar, 1.041, 0.003));
		line = max(line, band(y, 0.832, 0.009));
		if (x > 0.27) {
			line = band(x, 0.41, 0.012);
		}
		if (y > 0.87 && y < 0.955) {
			shadow = 0.27;
			line = max(band(y, 0.875, 0.004), band(y, 0.95, 0.004));
		}
	}
	ALBEDO = original;
	ROUGHNESS = 0.78;
	if (dye.a > 0.5) {
		float detail = dot(original, vec3(0.26, 0.63, 0.11));
		vec3 base = dye.rgb * (0.64 + 0.85 * sqrt(detail)) * shadow;
		float polish = (tier - 1.) * .2;
		vec2 grain = floor(fabric*vec2(267.,356.));
		float noise = fract(52.982 * fract(dot(grain,vec2(.06711,.005837)))) - .5;
		if (m < .25) {
			// Coarse linen and oiled hide retain the original painted folds.
			float weave = sin(fabric.x*620.) * sin(fabric.y*790.);
			base *= 1. + fine * (noise*.18 + (m < .1 ? weave*.068 : 0.));
			if (tier >= 3.) {
				float seam = abs(x - .066 - .043*abs(y-.86));
				float stitch = band(seam, .012, .002) * (.55+.45*cos(y*338.));
				line = max(line,stitch*fine);
			}
		} else if (m < .5) {
			// Staggered links with a dark opening and a glint on the upper arc.
			vec2 cells = fabric * vec2(41.,55.);
			cells.x += .5 * mod(floor(cells.y),2.);
			vec2 link = fract(cells)-.5;
			float ring = 1.-smoothstep(.055,.16,abs(length(link)-.36));
			base *= mix(.74,.44+ring*(.57+link.y*.76),fine);
			if (y < .19) base *= .58;
		} else {
			base *= 1.+fine*noise*.13;
		}
		if (tier == 1.) line *= .35;
		ALBEDO = mix(base, edge, line);
		METALLIC = mix(m*(.31+.54*polish),.55*polish,line);
		ROUGHNESS = mix(.91-polish*(.12+.76*m),.88-.62*polish,line);
	}
#ifdef STEALTH
	ALPHA = 0.36;
#endif
}
