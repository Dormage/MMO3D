// The phase is measured on the unworn piece so animation never slips on a fold.
uniform int family; // cloth, leather, mail, plate
uniform float tier;
uniform vec4 accent : source_color;
uniform bool lit = true;

float pulse(float phase) {
	if (tier < 4.) return 0.;
	if (tier < 5.) return .25 + .16*sin(2.*TIME);
	if (family == 0) {
		// Light rises along the embroidery.
		return pow(.5+.5*cos(phase-2.1*TIME),3.);
	}
	if (family == 1) {
		// Two short flashes chase each other along the stitches.
		float t = phase-3.1*TIME;
		return pow(max(0.,cos(t)),7.)+.6*pow(max(0.,cos(t+1.52)),12.);
	}
	if (family == 2) {
		// A glint travels down a chain, then back up.
		return pow(.5+.5*cos(phase-3.4*sin(1.7*TIME)),6.);
	}
	// The hot core of plate expands out towards its edges.
	return .19+.81*pow(.5+.5*cos(phase-2.8*TIME+.23*sin(5.6*TIME)),2.);
}

vec3 enamel(float wave) {
	vec3 peak = vec3(.87,1.,1.);
	if (family == 1) peak = vec3(.8,1.,.51);
	if (family == 3) peak = vec3(1.,.61,.12);
	return mix(accent.rgb,peak,wave*.76);
}
