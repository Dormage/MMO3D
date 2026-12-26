// A travelling front and split return strokes on the actual terrain. The
// fourth component is elapsed time, radius zero switches the effect off.
uniform vec4 discharge = vec4(0.);
vec3 ground_current(vec2 point) {
	if (discharge.z <= 0.) return vec3(0.);
	vec2 p = point-discharge.xy;
	float r = length(p)/discharge.z;
	if (r>=1.) return vec3(0.);
	float age = discharge.w;
	float clock = age*8.;
	float a = atan(p.y,p.x+.0001);
	float sector = a*9./TAU;
	float s = floor(sector+.5);
	float drift = sin(17.*s+clock*.61);
	float line = sector-s+.13*sin(21.*r+drift)+.057*sin(63.*r+s)+.034*sin(152.*r+3.*drift);
	float fork = abs(line)-.69*fract(3.*r+.21*sin(s));
	float d = min(abs(line),abs(fork)+.013)*max(.18,r);
	float energy = .48+.52*pow(.5+.5*cos(clock+3.*s-13.*r),3.);
	float wave = exp(-28.*abs(r-age*1.93));
	float filaments = exp(-124.*d)+.45*exp(-22.*d);
	float strength = smoothstep(.0,.18,age*2.35-r)*(1.-smoothstep(.59,1.,r));
	return (vec3(.11,.47,1.3)*(.15+energy*filaments)+vec3(.43,.88,1.)*exp(-245.*d)
		+vec3(.15,.55,1.)*wave)*strength*(1.-smoothstep(1.37,3.8,age));
}
