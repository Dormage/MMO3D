shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
uniform float ring;
uniform vec3 tone : source_color;

void vertex() {
	vec3 p = (MODELVIEW_MATRIX*vec4(VERTEX,1.)).xyz;
	POSITION = PROJECTION_MATRIX*vec4(p*(1.-.112/max(length(p),.2)),1.);
}

float line(float dist, float width) {
	return 1.-smoothstep(width,width+.009,abs(dist));
}

void fragment() {
	vec2 x = UV*2.-1.;
	float d = length(x);
	if (d>1.) discard;
	float a = atan(x.y,x.x+.00001);
	float sector = mod(a+PI/6.,PI/3.)-PI/6.;
	vec2 q = d*vec2(cos(sector),abs(sin(sector)));
	float t = max(age,0.);
	float glow = smoothstep(.08,.99,charge);
	float edge = line(d-.989,.007);
	float arch = length(q-vec2(.48,-.305))-.502;
	float petal = line(arch,.0045);
	float inner = line(length(q-vec2(.48,-.39))-.49,.0025);
	float gap = length(q-vec2(ring,0.));
	float track = line(gap-.128,.005);
	float star = line(abs(q.x-ring)+q.y-.088,.004);
	float scallop = line(d-.924-.022*cos(36.*a),.0025);
	float bars = line(sin(36.*a),.107)*smoothstep(.938,.949,d);
	float sweep = line(d-charge,.011);
	float beat = age<0.?0.:1.-smoothstep(.002,.092,abs(gap-t*2.56));
	float fracture = line(q.y-.056*abs(sin(q.x*24.))-.029,.003)*step(t,.5)*step(0.,age);
	float glass = (1.-smoothstep(-.02,.01,arch))*(.36+.32*cos(6.*a+50.*d));
	vec3 gold = vec3(1.,.62,.24);
	vec3 colour = tone*(.7+glow*.37)+gold*(.72*track+scallop+inner*.58+star+.82*bars);
	colour += gold*(beat*.43+.55*sweep+fracture)+edge*.29;
	float opacity = .09+.13*glow+glass*.26+edge+.75*petal+.74*track+.53*inner+
		.8*star+.61*scallop+.75*bars+.49*sweep+.56*beat+fracture;
	ALBEDO = colour;
	ALPHA = clamp(opacity,0.,.94)*(1.-smoothstep(.18,.66,t));
}
