shader_type sky;
float sparkle(vec2 p) {
	vec2 cell = floor(p);
	float seed = fract(sin(dot(cell,vec2(65.81,91.72)))*7315.07);
	float d = length(fract(p)-vec2(.21+.54*seed,.2+.6*fract(seed*17.)));
	return step(.88,seed)*exp(-d*47.)*(.46+.47*seed);
}
void sky() {
	vec3 d=EYEDIR;
	vec2 p=SKY_COORDS*vec2(2.,1.);
	float m=exp(-abs(d.y+.21+.13*sin(d.x*7.0+d.z*4.))*4.);
	float stars = sparkle(p*89.)+.45*sparkle(p*198.);
	COLOR = vec3(.053,.039,.096)+mix(vec3(.144,.046,.16),vec3(.071,.034,.083),.5+.5*d.x)*m+stars*vec3(1.,.8,.59);
}
