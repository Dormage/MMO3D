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
	float sweep = dot(local_point,vec3(.29,.92,.19));
	float t = pulse.x;
	float line = 1.-smoothstep(.0,.68,abs(sweep-(t*10.4-1.6)));
	float glow = pulse.y*(.24+line);
	if (layer==0) {
		float glint = pow(max(0.,cos(sweep*2.52-TIME*1.63)),23.);
		ALBEDO = vec3(.975,.435,.086);
		METALLIC = .63;
		ROUGHNESS = .32;
		EMISSION = vec3(1.,.51,.115)*(.3+.23*edge+.41*glint+.81*glow);
	} else if (layer==1) {
		ALBEDO = vec3(.372,.011,.061);
		ROUGHNESS = .6;
		EMISSION = vec3(.448,.016,.081)*(.31+edge*edge*.93+glow*1.38);
	} else {
		// Jade flames and the cut stones in the hat and coat.
		float heat = .5+.5*sin(sweep*8.-TIME*3.1);
		ALBEDO = vec3(.017,.32,.195);
		ROUGHNESS = .22;
		EMISSION = mix(vec3(.015,.87,.62),vec3(.41,1.,.78),edge*edge)
			*(.69+.38*heat+glow*1.6);
	}
}
