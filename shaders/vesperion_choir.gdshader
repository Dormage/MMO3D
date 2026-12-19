shader_type spatial;
render_mode cull_disabled, diffuse_lambert;

uniform int layer;
uniform vec2 pulse;
uniform bool furious;
varying vec3 local;

void vertex() {
	local = VERTEX;
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float rim = 1.-clamp(dot(NORMAL,VIEW),0.,1.);
	float glint = pow(max(0.,cos(local.y*3.1+abs(local.x)*2.6-TIME*1.52)),16.);
	float sweep = 1.-smoothstep(.0,.98,abs(local.y+abs(local.x)*.46-pulse.x*6.));
	float swell = pulse.y*(.56+.94*sweep);
	// Give the facets a soft skylight even underneath the graveyard trees.
	vec3 world_normal = mat3(INV_VIEW_MATRIX)*NORMAL;
	float sky = .54+.46*dot(world_normal,normalize(vec3(-.32,.8,.42)));
	vec3 cloth = mix(COLOR.rgb,sqrt(COLOR.rgb),.52);
	float patina = .95+.05*sin(local.x*29.+local.y*21.)*sin(local.z*36.-local.y*48.);
	vec3 soul = furious ? vec3(1.,.048,.17) : vec3(.018,.83,.68);
	ALBEDO = cloth*.58;
	if (layer==0) {
		ROUGHNESS = .89;
		EMISSION = sqrt(cloth)*(.29+.27*rim+.27*sky)+soul*rim*rim*(.09+.35*swell);
	} else if (layer==1) {
		METALLIC = .58;
		ROUGHNESS = .29;
		EMISSION = mix(cloth,vec3(.39,.21,.115),.22)*patina*(.35+.41*sky+.21*rim+.32*glint)+soul*swell*.24;
	} else if (layer==2) {
		ROUGHNESS = .43;
		EMISSION = cloth*(.18+.41*sky+.15*rim)+soul*.18*swell;
	} else if (layer==3) {
		vec3 glass = mix(cloth*vec3(.87,1.,1.)+vec3(.012,.06,.06),vec3(cloth.b,.066*cloth.b,cloth.g*.42),furious?.78:0.);
		ALBEDO = glass*.54;
		ROUGHNESS = .25;
		EMISSION = glass*(.42+.36*sky+.19*rim+.53*swell+.32*glint)+soul*swell*.11;
	} else {
		// Forehead and pendants keep their ruby colour through the key change.
		vec3 flame = mix(soul,vec3(1.,.035,.13),step(.5,cloth.r));
		ALBEDO = vec3(0.);
		EMISSION = flame*(1.24+.16*sin(TIME*3.+local.y)+1.85*swell);
	}
}
