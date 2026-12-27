shader_type spatial;
render_mode unshaded, cull_disabled;
uniform bool moth;
uniform bool runner;
void vertex() {
	float t = TIME * (1.0 + .08 * INSTANCE_CUSTOM.b);
	float phase = INSTANCE_CUSTOM.r * 6.283;
	float activity = INSTANCE_CUSTOM.g;
	if (UV.x == 1.0) {
		float span = abs(VERTEX.x);
		float beat = sin(t * (moth ? 26.0 : 17.0) + phase - span * 1.9);
		float angle = moth ? .51 + .91 * beat : (.1 + .97 * beat) * activity;
		if (!moth) {
			VERTEX.z -= span * .53 * (1.0 - activity);
			span *= mix(.21, 1.0, activity);
		}
		VERTEX.x = sign(VERTEX.x) * span * cos(angle);
		VERTEX.y += span * sin(angle);
	} else if (runner) {
		if (UV.x == 2.0) {
			VERTEX.x += max(0.,-VERTEX.z-.15) * .32 * sin(t*5.0+VERTEX.z*7.0+phase);
		} else if (UV.x == 3.0) {
			VERTEX.z += sign(VERTEX.x*VERTEX.z)*activity*.058*sin(t*40.0+phase);
		}
		VERTEX.x += sin(t*18.+phase+VERTEX.z*10.)*.024*activity;
	} else if (!moth) {
		float peck = pow(max(0.,sin(t*3.1+phase)),8.);
		VERTEX.y -= .16*smoothstep(.04,.21,VERTEX.z)*peck*(1.-activity);
	}
	COLOR.rgb *= mix(.84,1.16,INSTANCE_CUSTOM.b);
}
void fragment() {
	ALBEDO = COLOR.rgb * (moth ? 1.48 : .95);
}
