shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
uniform bool cathedral;

void vertex() {
	// Bias only the depth of the ward. The uneven stone tiles under the
	// ribs can otherwise cut whole wedges out of the indicated reach.
	vec3 v = (MODELVIEW_MATRIX*vec4(VERTEX,1.)).xyz;
	POSITION = PROJECTION_MATRIX*vec4(v*(1.-.33/max(length(v),.4)),1.);
}

// The outer ward is stationary at the server reach. The inner twelve
// lancets line up with the mouths of the vaults even at a custom reach.
void fragment() {
	vec2 p = UV*2.-1.;
	float d = length(p);
	if (d>1.) discard;
	float t = max(age,0.);
	float a = atan(p.x,p.y+.00001);
	float n = cathedral ? 12. : 6.;
	float cell = abs(fract(a*n/TAU+.5)-.5);
	float point = abs(d-.761-.255*cell);
	float glass = 1.-smoothstep(.006,.019,point);
	float rim = 1.-smoothstep(.007,.017,abs(d-.979));
	float diamond = abs(abs(d-.897)+cell*.36-.055);
	float script = (1.-smoothstep(.006,.016,diamond))+.55*(1.-smoothstep(.002,.006,abs(d-.942)));
	float cloud = sin(d*23.+cos(a*5.+4.*d)*2.-charge*8.-t*7.);
	float split = sin(27.*d+3.*a)*.043+sin(73.*d-2.*a)*.021;
	float vein = (1.-smoothstep(.0,.044,abs(cell-.23+split)))*smoothstep(.09,.34,d)*(1.-smoothstep(.72,.86,d));
	float advance = smoothstep(.0,.25,charge+d-1.);
	float echo = 0.;
	if (age>=0.) {
		float wave = d-t*3.47;
		echo = (1.-smoothstep(.0,.087,abs(wave)))*.80+.45*max(0.,1.-t*6.);
	}
	float runes = script*(.41+.84*charge);
	float jade = .86*rim + advance*(glass+vein*(.54+echo)+.14*(1.+cloud))+echo;
	ALBEDO = vec3(.013,.012,.048)+vec3(.017,1.05,.81)*jade+vec3(1.,.61,.17)*runes+vec3(.6,.58,.4)*echo;
	ALPHA = clamp(.22+advance*.34+jade+runes,0.,1.)*(1.-smoothstep(.986,1.,d))*(1.-smoothstep(.29,.66,t));
}
