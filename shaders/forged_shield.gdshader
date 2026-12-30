shader_type spatial;
render_mode cull_disabled;

// UV.x identifies wood, metal, stone or leather. UV.y is the ward's inlay
// mask. Object coordinates keep the grain continuous across separate facets.
varying vec3 local;
void vertex() {
	local = VERTEX;
}

float hash(vec2 p) {
	vec3 q = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
	q += dot(q,q.yzx+33.33);
	return fract((q.x+q.y)*q.z);
}

float noise_at(vec2 p) {
	vec2 cell = floor(p);
	vec2 f = smoothstep(vec2(0.),vec2(1.),fract(p));
	return mix(mix(hash(cell),hash(cell+vec2(1.,0.)),f.x),
	           mix(hash(cell+vec2(0.,1.)),hash(cell+vec2(1.)),f.x),f.y);
}

void fragment() {
	vec2 p = local.xy + local.z * vec2(.37,.23);
	vec3 dye = COLOR.rgb * COLOR.rgb;
	float detail = 1.-smoothstep(.002,.016,length(fwidth(p)));
	float grain = noise_at(p * 190.)-.5;
	float clouds = noise_at(p * 19.)-.5;
	if (UV.x < .5) {
		float plank = p.x*7.7+.5;
		float board = hash(vec2(floor(plank),1.));
		float seam = abs(fract(plank)-.5);
		float warp = p.x + .028*noise_at(p*vec2(8.,3.)) + .07*board;
		float fiber = noise_at(vec2(warp*253.,p.y*6.));
		dye *= .69+.44*board + .32*clouds + detail*(.55*(fiber-.5)+.19*grain);
		dye *= 1.-.78*smoothstep(.454,.5,seam);
		dye += vec3(.12,.054,.019)*(1.-smoothstep(.0,.02,abs(seam-.449)));
		ROUGHNESS = .69;
	} else if (UV.x < 1.5) {
		// Broad, moving bands of sky reflection remain visible in interiors.
		vec3 r = reflect(-VIEW,NORMAL);
		float band = sin(6.*r.y+3.*r.x+local.x*8.+local.y*4.+.16*clouds);
		dye *= .93+.13*band+.16*clouds+detail*(.19*grain+.11*noise_at(p*vec2(35.,680.)));
		METALLIC = .38;
		ROUGHNESS = .32+.08*clouds;
		EMISSION = dye*(.105+.25*pow(max(0.,band),8.));
	} else if (UV.x < 2.5) {
		METALLIC = .27;
		ROUGHNESS = .16;
		EMISSION = dye*(.46+.33*sin(dot(NORMAL,VIEW)*24.));
	} else {
		dye *= 1.+.45*grain*detail;
		ROUGHNESS = .78;
	}
	ALBEDO = dye;
}
