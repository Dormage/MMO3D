// Subsurface silhouettes in the water pass. The shoreline depth mask hides
// them under the bank and the existing caustics and reflections sit above.
vec3 shoal(vec3 water, vec2 p, float depth, float t) {
	vec2 cell = floor(p / 9.);
	float seed = fract(sin(dot(cell,vec2(23.18,61.43)))*1273.93);
	if (seed < .32 || depth < .14) return water;
	float a = t*(.44+.23*seed)+seed*62.83;
	a += .54*sin(a*1.52);
	vec2 forward = vec2(cos(a),sin(a));
	vec2 side = vec2(-forward.y,forward.x);
	vec2 rel = mod(p,9.)-4.5+side*(1.9+.43*seed);
	if (dot(rel,rel)>2.25) return water;
	vec2 q = vec2(dot(rel,forward),dot(rel,side));
	float mask = 0.;
	float flash = 0.;
	for (int i=0; i<3; i++) {
		float k = float(i);
		vec2 f = q + vec2(.52*k-.52+.13*sin(t*2.7+k), .43*sin(4.2*k+t*1.3));
		f.y += .059*sin(10.*t+k+f.x*13.)*smoothstep(.0,.32,-f.x);
		float body = length(f*vec2(4.3,12.));
		float fin = max(abs(f.x+.253)*13.,abs(f.y)*12.+(f.x+.32)*7.);
		mask = max(mask,1.-smoothstep(.67,1.14,min(body,fin)));
		flash = max(flash,(1.-smoothstep(.0,.83,body))*max(0.,sin(t*3.+k)));
	}
	float cover = smoothstep(.14,.43,depth);
	return water*(1.-.56*mask*cover)+vec3(.11,.18,.15)*flash*cover;
}
