shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
uniform bool crown;
varying vec2 ground;
void vertex() {
	ground=VERTEX.xz;
}

// Distances to seven branching glass fractures. The outside edge stays at
// the supplied combat radius as the advancing inner line counts down.
float cut(float x,float w) {
	return 1.-smoothstep(.0,w+fwidth(x),abs(x));
}

void fragment() {
	vec2 p = ground;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	float n = crown?7.:4.;
	float i = floor(a*n/TAU+.5);
	float axis = i*TAU/n;
	vec2 q = vec2(dot(p,vec2(cos(axis),sin(axis))),dot(p,vec2(-sin(axis),cos(axis))));
	float t = max(age,0.);
	float glow = 1.-smoothstep(.01,.37,t);
	vec3 violet=vec3(.47,.088,1.);
	vec3 cyan=vec3(.085,.91,1.);
	vec3 gilt=vec3(1.,.61,.14);
	vec3 hue=mix(violet,cyan,.52+.48*cos(axis*3.));
	float edge = cut(d-.984,.009);
	float mark = cut(abs(q.x-.845)+abs(q.y)*.86-.137,.012);
	float rune = cut(abs(q.x-.837)+abs(q.y)*.72-.055,.009);
	float saw = abs(fract(q.x*6.+sin(axis*3.))-.5);
	float crack = q.y+.078*(saw-.25)+.023*(abs(fract(q.x*17.+i)-.5)-.25);
	float fork = abs(crack)-.59*mod(q.x+.12,.247);
	float fracture = cut(crack,.012)+cut(fork,.006)*(1.-smoothstep(.014,.145,abs(crack)));
	float sweep = smoothstep(.0,.18,charge+.12-d);
	float power = smoothstep(.0,.4,charge);
	float split = fracture*smoothstep(.07,.24,d)*sweep;
	float clock = cut(d-.88*charge,.013);
	float flare = 0.;
	if (age>=0.) {
		float wave = d-.96*(1.-pow(1.-clamp(t*3.04,0.,1.),2.));
		flare = glow*(.88*cut(wave,.057)+.42*exp(-abs(wave)*10.)+1.23*exp(-4.3*d));
		clock = 0.;
	}
	float facets = .08+.16*step(0.,crack)+.06*step(0.,fork);
	vec3 ink = vec3(.024,.012,.102)+facets*hue*(.21+.53*sweep);
	float glyph = (mark+rune*1.6)*power;
	float rim = edge + .44*cut(d-.93,.004);
	float shine = rim+split*(.46+.47*charge)+flare+clock*.61;
	if (crown && age>=0.) {
		float path=abs(sin(1.5*(a-5.24*d/.95)));
		float front=age-.31*d/.95;
		float spiral=exp(-path*9.)*smoothstep(-.04,.01,front)*(1.-smoothstep(.06,.32,front));
		shine+=spiral;
		hue=mix(vec3(.06,.36,1.),violet,smoothstep(.04,.31,front));
	}
	ALBEDO=ink+hue*shine*1.53+gilt*glyph*1.47+.61*shine*shine;
	ALPHA=clamp(.24+.27*power+shine+glyph,0.,1.)*(1.-smoothstep(.989,1.,d))*(1.-smoothstep(.22,.6,t));
}
