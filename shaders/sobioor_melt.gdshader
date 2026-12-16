shader_type spatial;
render_mode unshaded;
varying vec2 ground;
void vertex() {
	ground = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

vec2 hash2(vec2 p) {
	vec3 q = fract(p.xyx * vec3(0.1031,0.1030,0.0973));
	q += dot(q, q.yzx + 33.33);
	return fract((q.xx + q.yz) * q.zy);
}

void fragment() {
	vec2 p = ground * 0.63;
	float t = TIME * 0.32;
	p += .19*sin(p.yx*2.1+t) + .065*sin(p.yx*5.7-t) + .028*sin(p*15.0+t);
	vec2 cell = floor(p);
	vec2 f = fract(p);
	float first = 8.0;
	float second = 8.0;
	for (int i = -1; i <= 1; i++) {
		for (int j = -1; j <= 1; j++) {
			vec2 off = vec2(float(i),float(j));
			vec2 v = off + .5 + .37*sin(t + 6.283*hash2(cell+off)) - f;
			float d = dot(v,v);
			second = min(second,max(first,d));
			first = min(first,d);
		}
	}
	float gap = second-first;
	float heat = .5+.5*sin(p.x*1.6+p.y+2.0*t);
	vec3 crust = mix(vec3(.065,.008,.014),vec3(.75,.045,.009),heat);
	vec3 melt = mix(crust,vec3(2.0,.19,.005),1.0-smoothstep(.03,.38,gap));
	ALBEDO = mix(melt,vec3(3.2,1.15,.09),1.0-smoothstep(.0,.075,gap));
}
