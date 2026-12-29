shader_type spatial;
render_mode cull_disabled, diffuse_burley;
uniform sampler2D masonry : source_color, repeat_enable, filter_linear_mipmap;
uniform vec3 stone : source_color;
uniform vec3 jewel : source_color;
varying vec3 local;
varying vec3 axis;

void vertex() {
	local = VERTEX;
	axis = abs(NORMAL);
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	vec2 plane = axis.y > max(axis.x,axis.z) ? local.xz : (axis.x > axis.z ? local.zy : local.xy);
	vec3 grain = texture(masonry,plane*.68).rgb;
	float veins = dot(grain,vec3(.3,.55,.15));
	if (UV.x < .5) {
		ALBEDO = COLOR.rgb * stone * (.19 + 1.24*grain*grain);
		// Recessed mortar joints around the foundation and its exposed courses.
		if (local.y < .245) {
			float seam = abs(fract(atan(local.z*2.,local.x+.00001)*3.81972)-.5);
			float gap = max(smoothstep(.45,.5,seam),smoothstep(.45,.5,abs(fract(local.y*3.)-.5)));
			ALBEDO *= 1.-.52*gap;
		}
		ROUGHNESS = .87;
	} else if (UV.x < 1.5) {
		ALBEDO = COLOR.rgb*(.62 + veins);
		METALLIC = .55;
		ROUGHNESS = .32 + .25*veins;
		EMISSION = COLOR.rgb*.105;
	} else {
		float angle = atan(local.y-1.86,local.x+.00001);
		float wave = pow(.5+.5*cos(angle*3.-TIME*2.7),5.);
		ALBEDO = jewel*.24;
		ROUGHNESS = .18;
		EMISSION = jewel*(.38 + wave*1.35 + .42*axis.y) + vec3(.24,.38,.43)*wave;
	}
}
