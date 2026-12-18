shader_type spatial;
render_mode unshaded, cull_disabled;

// The local X axis is wingspan and +Z is the beak. Bank through an
// elliptical turn, alternating short flapping bursts with glides.
void vertex() {
	float seed=INSTANCE_CUSTOM.x;
	float t=TIME;
	float phase=seed*6.28+t*.47;
	float cycle=t*18.+seed*21.;
	float glide=smoothstep(.3,.84,sin(t*1.28+seed*3.7));
	float flap=mix(.76*sin(cycle),.19,glide)+.28;
	float a=abs(VERTEX.x);
	VERTEX.y+=a*sin(flap);
	VERTEX.x*=cos(flap);
	vec3 dir=normalize(vec3(-sin(phase),.15*cos(phase*2.),cos(phase)*.68));
	vec3 right=normalize(cross(vec3(0.,1.,0.),dir)+vec3(0.,.29,0.));
	VERTEX=right*VERTEX.x+dir*VERTEX.z+cross(dir,right)*VERTEX.y;
	VERTEX+=vec3(10.3*cos(phase),1.2*sin(phase*2.)+seed,7.*sin(phase));
}
void fragment() {
	ALBEDO=COLOR.rgb;
}
