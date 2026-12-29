shader_type spatial;
render_mode diffuse_lambert;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
varying vec3 local_pos;

void vertex() {
	local_pos = VERTEX;
}

void fragment() {
	// Object-space grain flows from the tread over the edge of each step.
	vec2 p = local_pos.xy + local_pos.z * vec2(.37, -.84);
	vec3 coarse = texture(grain, p*.39).rgb;
	vec3 fleck = texture(grain, p*2.1).rgb;
	vec3 c = COLOR.rgb;
	ROUGHNESS = .65;
	if (COLOR.a < .36) {
		float seam = dot(p,vec2(1.35,.81)) + coarse.r*1.78 + fleck.g*.168;
		float vein = 1.0-smoothstep(.01,.097+fwidth(seam),abs(fract(seam)-.5));
		c *= (.53+.23*coarse.g+.105*fleck.r) * (1.-.33*vein);
		ROUGHNESS = .38;
	} else if (COLOR.a < .62) {
		c *= .29 + .23*coarse.g + .25*fleck.r + .13*texture(grain,p*7.4).g;
		ROUGHNESS = .91;
	} else if (COLOR.a < .88) {
		EMISSION = c*.72;
	} else {
		c *= .76 + .2*fleck.g;
		METALLIC = .32;
		ROUGHNESS = .46;
	}
	ALBEDO = c;
}
