shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
void fragment(){
	vec2 p = UV*2.-1.;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	float t = max(age,0.);
	float sand = .5+.28*sin(6.*a+31.*d-charge*11.-t*9.)+.22*sin(13.*a+62.*d-t*15.);
	float angle = mod(a+.261799,.523599)-.261799;
	vec2 q = vec2(cos(angle),abs(sin(angle)))*d;
	float mark = abs(abs(q.x-.71)+q.y*2.15-.23);
	float gild = exp(-156.*mark)+exp(-142.*abs(d-.983));
	float fault = abs(q.y-.045-.026*sin(26.*d+floor(a*1.91))-.013*sin(81.*d));
	float wave = age<0.?0.:exp(-22.*abs(d-t*2.65));
	float split = exp(-110.*fault)*smoothstep(.12,.29,d)*smoothstep(.6,1.,charge);
	float blaze = gild+wave+split;
	ALBEDO = vec3(.078,.021,.062)+vec3(.69,.26,.042)*sand*charge+vec3(2.,.84,.12)*blaze;
	ALPHA = clamp(.18+.34*sand*charge+blaze,0.,1.)*(1.-smoothstep(.985,1.,d))*(1.-smoothstep(.36,1.7,t));
}
