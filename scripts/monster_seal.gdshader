shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform vec3 tone : source_color;
uniform float phase;
uniform float lobes;
void fragment() {
	vec2 p = UV*2.0-1.0;
	float r = length(p);
	float a = atan(p.y,p.x+.00001);
	float wave = max(phase-1.0,0.0);
	float petal = abs(cos((a+phase*.85)*lobes*.5));
	float line = 1.0-smoothstep(.008,.045,abs(r-.55-.3*petal));
	float ring = 1.0-smoothstep(.006,.034,abs(r-.89));
	float pulse = 1.0-smoothstep(.01,.16,abs(r-wave*1.65));
	float power = (.86*line+ring*petal)*min(phase,1.0)+step(1.0,phase)*pulse*1.65;
	ALBEDO = mix(tone*1.7,vec3(2.),smoothstep(1.,2.,power));
	ALPHA = min(power,1.0)*(1.0-smoothstep(.95,1.,r))*(1.0-smoothstep(1.,1.76,phase));
}
