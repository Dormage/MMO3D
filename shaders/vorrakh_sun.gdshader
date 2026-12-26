shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled;

uniform float phase;
uniform bool eclipse;

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		INV_VIEW_MATRIX[0]*length(MODEL_MATRIX[0].xyz),
		INV_VIEW_MATRIX[1]*length(MODEL_MATRIX[1].xyz),
		INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
}

void fragment() {
	vec2 x = UV*2.-1.;
	float d = length(x);
	float a = atan(x.y,x.x+.00001);
	float spin = phase*12.;
	float arc = sin(6.*a+spin-11.*d)+.52*sin(17.*a-spin+4.*d)+.22*sin(39.*a+spin);
	float edge = .411+(eclipse?.009:.026)*arc;
	float rim = abs(d-edge);
	float ring = 1.-smoothstep(.004,.038,rim);
	float flares = exp(-8.*rim)*(.87+.52*arc);
	float plume = exp(-3.3*rim)*(.46+.32*sin(23.*a+spin-18.*d));
	float stream = sin(a*5.+spin*1.52-19.*d+arc*.58)*.5+.5;
	float hot = 1.-smoothstep(.02,.38,d);
	vec3 flame = mix(vec3(1.,.092,.006),vec3(1.46,.75,.084),stream);
	vec3 surface = flame+vec3(.67,.61,.41)*hot;
	// Occlude the star progressively as the wyrm emerges.
	float black = eclipse ? (1.-smoothstep(.94,1.065,phase))*
		(1.-smoothstep(.35,.404,length(x-vec2((1.-smoothstep(.22,.62,phase))*.78,0.)))) : 0.;
	vec3 disk = mix(surface,vec3(.049,.012,.079)+.21*flame*stream*d,black);
	float loops = 1.-smoothstep(.008,.025,abs(d-.54-.14*sin(7.*a+spin-4.*d)));
	vec3 gas = flame*(1.16*plume+flares+.73*loops)+vec3(1.6,1.29,.49)*ring;
	ALBEDO = mix(disk,gas,smoothstep(.35,edge,d)) + ring*vec3(1.,.63,.18);
	ALPHA = (1.-smoothstep(.68,1.,d))*clamp(1.-smoothstep(edge-.02,edge+.07,d)+ring+flares+plume+.44*loops,0.,1.);
}
