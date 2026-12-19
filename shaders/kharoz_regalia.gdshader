shader_type spatial;
render_mode cull_disabled, diffuse_lambert;

uniform int layer;
uniform vec2 pulse;
varying vec3 local_point;

void vertex() {
	local_point = VERTEX;
}

void fragment() {
	float edge = 1.-abs(dot(NORMAL,VIEW));
	float sweep = dot(local_point,vec3(.39,.91,.26));
	float blaze = 1.-smoothstep(.0,.68,abs(sweep-(pulse.x*9.-1.)));
	if (layer==0) {
		// Burnished high points catch a narrow glint along the fan.
		float glint = pow(max(0.,cos(sweep*2.-TIME*1.54)),18.);
		ALBEDO = vec3(.96,.465,.095);
		METALLIC = .54;
		ROUGHNESS = .31;
		EMISSION = vec3(1.,.61,.21)*(.34+.34*edge+.48*glint+pulse.y*(.55+blaze));
	} else if (layer==1) {
		float rim = edge*edge;
		ALBEDO = vec3(.072,.048,.155);
		METALLIC = .31;
		ROUGHNESS = .38;
		EMISSION = vec3(.099,.121,.317)*(.78+rim)+vec3(.04,.75,.98)*(blaze+.4*rim)*pulse.y;
	} else {
		// The disk's two planar caps use the rig writer's .35 UV scale.
		vec2 q = vec2(1.-UV.y,UV.x-5.56*.35)/(.35*1.56);
		float d = length(q);
		float a = atan(q.y,q.x+.00001);
		float gas = sin(a*13.-TIME*.75+sin(a*5.+TIME)*2.+d*12.);
		float ring = smoothstep(.69,.983,d+.027*gas);
		ALBEDO = vec3(.009,.004,.021);
		float rune = abs(abs(d-.575)+abs(fract(a*12./TAU+.5)-.5)*.49-.196);
		float corona = 1.-smoothstep(.0,.017,rune);
		EMISSION = vec3(.058,.025,.113)*d + vec3(1.,.198,.016)*ring*(.62+1.9*pulse.y)
			+ vec3(1.,.36,.06)*corona*(.13+.47*pulse.y);
		ROUGHNESS = 1.;
		SPECULAR = 0.;
	}
}
