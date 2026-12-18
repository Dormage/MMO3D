shader_type spatial;
render_mode unshaded, cull_disabled;
void vertex() {
	float t=TIME;
	float k=INSTANCE_CUSTOM.x*6.283;
	float flap=sin(t*39.+k);
	float a=t*(.72+INSTANCE_CUSTOM.y*.51)+k;
	vec2 path=vec2(2.23*sin(a),1.38*sin(2.*a));
	vec2 dir=normalize(vec2(2.23*cos(a),2.76*cos(2.*a)));
	vec3 p=VERTEX;
	p.y+=abs(p.x)*flap*.81;
	p.x*=1.-abs(flap)*.35;
	p.xz=mat2(vec2(dir.y,-dir.x),dir)*p.xz;
	VERTEX=p+vec3(path.x,.41*sin(2.1*t+k)+.14*sin(4.5*t+k),path.y);
}

void fragment() {
	vec3 wing=mix(vec3(.21,.71,1.),vec3(.69,1.,1.),UV.y);
	ALBEDO=mix(vec3(1.,.69,.13),wing,UV.x)*1.48;
}
