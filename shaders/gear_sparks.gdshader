shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec4 tint : source_color;
uniform float tier;
uniform bool rim;
uniform float count;
varying float phase;
varying float twinkle;

void vertex() {
	float id = float(INSTANCE_ID);
	// Shield lights travel in order around the sampled perimeter.
	phase = rim ? id*TAU/count*3.0-TIME*3.4 : id*2.39996+TIME*4.0;
	twinkle = pow(max(0.,cos(phase)),6.);
	vec4 center = VIEW_MATRIX * MODEL_MATRIX[3];
	center.xy += VERTEX.xy * length(MODEL_MATRIX[0].xyz) * (0.8 + 0.38*twinkle);
	POSITION = PROJECTION_MATRIX * center;
}

void fragment() {
	vec2 p = abs(UV*2.-1.);
	float r = length(p);
	float fog = pow(max(1.-r,0.),2.6);
	float star = max(0.,1.-sqrt(p.x)-sqrt(p.y));
	float bead = 1.-smoothstep(0.04,0.20,r);
	vec3 hue = tint.rgb;
	if (tier >= 6.) {
		hue = mix(hue,vec3(0.19,0.21,1.),smoothstep(-0.2,0.7,sin(phase)));
	}
	vec3 light;
	if (rim) {
		float peak = tier >= 4. ? twinkle : 0.;
		light = hue*(fog*(0.18+0.66*peak) + bead*0.31) + vec3(star*peak*0.97);
		ALPHA = 0.115*tier;
	} else {
		light = hue*(fog + bead) + vec3(0.96,0.92,1.)*(star*2.2+bead*0.44);
		ALPHA = COLOR.a * (0.64+twinkle*0.36);
	}
	// Transparent portrait viewports also composite alpha. Put the falloff
	// in coverage so the unlit corners of the billboard stay transparent.
	float coverage = min(1., max(light.r, max(light.g, light.b)));
	ALBEDO = light / max(coverage, 0.0001);
	ALPHA *= coverage;
}
