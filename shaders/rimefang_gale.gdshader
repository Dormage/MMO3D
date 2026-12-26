shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;

// A strip per current. Taper both ends so the ice wind has no visible seams.
uniform vec3 mouth;
uniform float reach;
uniform float wind;
uniform float age;
varying float energy;
varying float hue;
void vertex() {
	float i=float(INSTANCE_ID);
	float u=UV.y;
	float side=UV.x*2.-1.;
	float seed=fract(i*.618034);
	float t=age<0.?fract(wind*1.43+seed):smoothstep(.0,.68,age);
	float s=clamp(t-.35*u,0.,1.);
	float a=i*2.4+s*2.7+wind*3.;
	float width=sin(PI*u);
	float r=reach*(1.-s*s);
	vec3 dir=vec3(cos(a),0.,sin(a));
	vec3 pos=dir*r+vec3(0.,.26+sin(PI*s)*(.8+2.6*seed),0.);
	pos+=mouth*s*s;
	energy=sin(PI*t)*smoothstep(.09,.58,wind);
	if(age>=0.) {
		// Explode from the base, curl up, then shear into the slipstream.
		s=clamp(t*1.55-.57*u,0.,1.);
		a=i*2.4+s*.83;
		dir=vec3(cos(a),0.,sin(a));
		pos=dir*reach*(.15+.84*(1.-pow(1.-s,3.)));
		pos.y=.12+(.35+4.4*seed)*s*s;
		energy=(1.-smoothstep(.09,.64,age))*smoothstep(0.,.08,age);
	}
	pos+=(vec3(0.,1.,0.)+dir*.6)*side*width*(.12+seed*.29);
	VERTEX=pos;
	hue=seed;
}
void fragment() {
	float d=abs(UV.x*2.-1.);
	vec3 aurora=mix(vec3(.29,.2,1.),vec3(.04,1.,.92),hue);
	ALBEDO=aurora+vec3(.5,.8,1.)*exp(-19.*d);
	ALPHA=energy*(1.17*exp(-8.*d)+.46*(1.-smoothstep(.0,1.,d)))*sin(PI*UV.y);
}
