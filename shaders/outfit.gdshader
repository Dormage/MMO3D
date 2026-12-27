shader_type spatial;
uniform sampler2D costume : source_color;
uniform vec4 torso : source_color;
uniform vec4 legs : source_color;
uniform vec4 boots : source_color;
uniform vec4 trim_top : source_color;
uniform vec4 trim_legs : source_color;
uniform vec4 trim_boots : source_color;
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
	vec3 trim = trim_top.rgb;
	float line = 0.0;
	float shadow = 1.0;
	if (y < 0.39) {
		dye = boots;
		trim = trim_boots.rgb;
		m = boots_metal;
		tier = boots_tier;
		line = max(band(y, 0.364, 0.012), band(y, 0.149, 0.008));
		shadow = y < 0.053 ? 0.12 : 1.0;
	} else if (y < 0.806) {
		dye = legs;
		trim = trim_legs.rgb;
		m = legs_metal;
		tier = legs_tier;
		line = max(band(y, 0.435, 0.007), band(y, 0.686 - x * 0.3, 0.008));
		shadow = y < 0.45 ? 0.56 : 1.0;
	} else {
		float collar = y - min(x, 0.18) * 0.76;
		line = max(band(collar, 1.083, 0.011), band(collar, 1.041, 0.003));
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
		if (m > 0.25 && m < 0.5) {
			vec2 cells = vec2(x * 52.0, y * 60.0);
			cells.x += 0.5 * mod(floor(cells.y), 2.0);
			base *= 0.72 + 0.28 * smoothstep(0.32, 0.48, length(fract(cells) - 0.5));
		}
		ALBEDO = mix(base, trim, line);
		METALLIC = mix(m, 0.48, line);
		ROUGHNESS = mix(0.78 - m * 0.58, 0.29, line);
#ifndef STEALTH
		if (tier >= 3.) {
			float pulse = tier >= 5. ? 0.75 + 0.25*sin(4.8*TIME) : 0.56;
			float sweep = pow(max(0.,cos(y*10.0-x*5.0-TIME*4.0)),5.);
			float rim = pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
			vec3 hue = tier >= 6. ? mix(vec3(1.,0.06,0.12),vec3(0.22,0.26,1.),sweep) : trim;
			EMISSION = hue * (tier-2.) * (line * (0.29*pulse + sweep*0.32) + rim*0.17*pulse);
		}
#endif
	}
#ifdef STEALTH
	ALPHA = 0.36;
#endif
}
