shader_type spatial;
render_mode cull_disabled, unshaded;
uniform float charge;
uniform float age;
varying vec3 point;

void vertex() {
	point = VERTEX;
}

void fragment() {
	vec2 p = point.xz;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	float shine = 1.-smoothstep(.0,.28,abs(p.x+.32*p.y-2.6*charge+1.24));
	float ridge = .5+.5*cos(a*32.);
	float mint = step(.736,d)*step(d,.842)*step(.45,ridge);
	vec3 brass = vec3(.96,.43,.053)*(.84+.39*abs(dot(NORMAL,VIEW))+.44*shine);
	vec3 col = vec3(.09,.021,.036)+.19*brass*shine;
	col += brass*(mint+smoothstep(.856,.905,d)+1.-smoothstep(.018,.056,abs(d-.666)));
	vec2 h = abs(p);
	float frame = max(abs(h.y-.444),h.x-.328);
	float pinch = max(abs(h.x-h.y*.685),h.y-.465);
	float hourglass = 1.-smoothstep(.036,.078,min(frame,pinch));
	float glint = 1.-smoothstep(.03,.135,abs(d-.45-charge*.55));
	col += vec3(.073,1.26,.78)*(hourglass+.46*glint);
	if (abs(point.y)<.105) col = brass*(.59+.42*ridge);
	ALBEDO = col+vec3(1.,.79,.31)*step(0.,age)*(1.-smoothstep(0.,.17,age));
}
