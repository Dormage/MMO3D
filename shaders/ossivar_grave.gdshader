shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
void fragment(){
	vec2 p = UV*2.-1.;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	float t = max(age,0.);
	float edge = exp(-150.*abs(d-.984));
	float vein = abs(sin(9.*a+sin(d*17.+3.*a)*.47+.21*sin(63.*d+a)));
	float fissure = exp(-19.*vein)*smoothstep(.07,.27,d);
	float vapour = .5+.25*sin(34.*d-11.*charge+sin(7.*a+6.*d)*3.)+.25*sin(19.*p.y+cos(p.x*17.)*2.+t*11.);
	float open = smoothstep(.0,.28,charge+d-1.);
	float flash = age<0.?0.:.58*exp(-8.*t)+.64*exp(-24.*abs(d-1.+t*2.7));
	float soul = edge+open*(fissure+.23*vapour)+flash;
	ALBEDO = vec3(.01,.027,.067)+vec3(.01,1.34,.97)*soul+vec3(.42,.41,.19)*pow(soul,3.);
	ALPHA = clamp(.15+open*.4+soul,0.,1.)*(1.-smoothstep(.986,1.,d))*(1.-smoothstep(.31,1.6,t));
}
