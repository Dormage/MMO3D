shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
void fragment(){
	vec2 p = UV*2.-1.;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	float t = max(age,0.);
	float edge = exp(-156.*abs(d-.984));
	float angle = mod(a+.392699,.785398)-.392699;
	vec2 q = vec2(cos(angle),abs(sin(angle)))*d;
	float coin = length(q-vec2(.734,0.));
	float mint = exp(-122.*abs(coin-.143))+exp(-142.*abs(abs(q.x-.734)+q.y-.095));
	float spoke = exp(-146.*q.y)*smoothstep(.34,.52,d);
	float chain = exp(-88.*abs(length(vec2(fract(32.*a/TAU)*.15-.075,(d-.91)*1.6))-.057));
	float wave = age<0.?0.:exp(-22.*abs(d-1.+t*2.7));
	float fog = .5+.27*sin(5.*a+26.*d-12.*charge)+.23*sin(13.*a+18.*d+9.*t);
	float soul = edge+wave+spoke*(1.-smoothstep(.48,.6,d))+.36*fog*charge;
	ALBEDO = vec3(.024,.012,.061)+vec3(.02,1.48,1.)*soul+vec3(1.86,.8,.12)*(mint+chain);
	ALPHA = clamp(.18+.21*charge+soul+mint+chain,0.,1.)*(1.-smoothstep(.986,1.,d))*(1.-smoothstep(.36,1.5,t));
}
