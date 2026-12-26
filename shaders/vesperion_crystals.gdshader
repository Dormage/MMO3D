shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D floor_map : filter_linear, repeat_disable;
uniform float age;
uniform float radius;
uniform float offset;
uniform float yaw;
varying vec3 gleam;
float hash(float n) {
	vec3 p = fract(vec3(n)*vec3(.1031,.11369,.13787));
	p += dot(p,p.yzx+19.19);
	return fract((p.x+p.y)*p.z);
}

void vertex() {
	float id = float(INSTANCE_ID);
	float n = id+offset;
	float a = hash(n), b = hash(n+13.3), c = hash(n+41.2), d = hash(n+302.7);
	float ray = mod(id,6.)-2.5;
	// Six winding streams converge on the target. A smaller outer spray
	// follows the circular bell impacts all round the boss.
	float angle = ray*.174 + .18*sin(8.*a+ray*1.6)+.19*(b-.5);
	if (d<.21) { angle = b*TAU; }
	float dist = .08+.89*sqrt(a);
	vec2 dir = vec2(sin(angle),cos(angle));
	float t = age-.13*c;
	float travel = clamp(t/(.12+.55*dist),0.,1.);
	float arc = 4.*travel*(1.-travel);
	vec2 loc = dir*radius*dist*(1.-pow(1.-travel,1.64));
	loc += arc*(b-.5)*vec2(dir.y,-dir.x)*.89;
	vec2 world = mat2(vec2(cos(yaw),-sin(yaw)),vec2(sin(yaw),cos(yaw)))*loc;
	float width = float(textureSize(floor_map,0).x);
	vec2 coord = .5+.5*world/radius*(width-1.)/width;
	float floor_y = textureLod(floor_map,coord,0.).r;
	float fade = smoothstep(0.,.062,t)*(1.-smoothstep(1.28+1.12*c,2.14+1.16*c,age));
	float h = (.056+.14*b+.47*pow(d,10.)) * fade;
	float spin = arc*(c-.5)*8.+(1.-arc)*(.15+.45*c);
	vec3 axis = normalize(vec3(sin(spin)*dir.x,cos(spin),sin(spin)*dir.y));
	vec3 side = vec3(dir.y,0.,-dir.x);
	vec3 pos = axis*(VERTEX.y*h) + (side*VERTEX.x+cross(axis,side)*VERTEX.z)*h*.245;
	pos += vec3(loc.x,floor_y+.041+arc*(.26+2.17*c*c)+.07*h,loc.y);
	VERTEX = pos;
	float flash = pow(.5+.5*sin(age*12.+n),18.);
	vec3 tint = mix(vec3(.39,.047,1.),vec3(.022,.44,1.),smoothstep(.19,.78,b));
	gleam = (tint*(.85+arc*.88+flash*1.4)+vec3(.26,.66,1.)*flash*.73)*(.38+.74*COLOR.r);
}
void fragment() {
	ALBEDO = gleam;
}
