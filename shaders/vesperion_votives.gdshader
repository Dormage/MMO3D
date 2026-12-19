shader_type spatial;
render_mode unshaded, cull_disabled;
uniform bool furious;
varying vec3 tint;

void vertex() {
	float id = float(INSTANCE_ID);
	float t = fract(TIME*.163 + id*.618034);
	float a = id*2.4 + TIME*.43;
	float radius = 2.45+.65*sin(id*7.1+t*TAU);
	float h = .14+t*7.8;
	vec3 size = vec3(.064,.21,.064)*sin(t*PI);
	if (id<18.) {
		a = TAU*id/18.-TIME*.46;
		radius = 2.3;
		h = .41+.15*sin(a*6.+TIME*2.);
		size = vec3(.091,mod(id,3.)<.5?.47:.21,.091);
	}
	VERTEX = VERTEX*size+vec3(radius*cos(a),h,radius*sin(a));
	tint = mod(id,3.)<.5 ? vec3(1.7,.83,.16) : (furious?vec3(1.8,.05,.19):vec3(.11,1.45,1.31));
}

void fragment() {
	ALBEDO = tint;
}
