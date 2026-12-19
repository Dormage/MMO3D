shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float phase;
uniform float strength;
uniform bool nova;

void vertex() {
	float radius = length(MODELVIEW_MATRIX[0].xyz);
	MODELVIEW_MATRIX = mat4(vec4(radius,0.,0.,0.),vec4(0.,radius,0.,0.),vec4(0.,0.,radius,0.),MODELVIEW_MATRIX[3]);
}

void fragment() {
	vec2 q = UV*2.-1.;
	float d = length(q);
	float a = atan(q.y,q.x+.00001);
	float time = phase*12.;
	float spit = sin(8.*a+time-9.*d+sin(11.*a+time*.72)*1.62);
	float whorl = .46+.27*spit+.26*sin(17.*a+time*2.7+10.*d);
	float ray = pow(max(0.,cos(a*12.+time*.27)),12.);
	float r = nova?.464:.272;
	float ring = 1.-smoothstep(.003,.083,abs(d-r-.019*spit));
	float gas = 1.-smoothstep(r-.15,.72+.16*whorl+.112*ray,d);
	float heat = ring+gas*whorl;
	vec3 plasma = mix(vec3(.88,.063,.015),vec3(1.34,.57,.047),heat);
	plasma += vec3(1.,.89,.38)*ring;
	float shadow = 1.-smoothstep(r-.063,r,d);
	ALBEDO = mix(plasma,nova?vec3(.026,.004,.046):vec3(1.35,1.12,.62),shadow);
	ALPHA = clamp(shadow+ring+.93*gas+ray*.45*(1.-smoothstep(.34,1.,d)),0.,1.)*strength;
}
