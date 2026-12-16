shader_type spatial;
render_mode cull_disabled, unshaded;
varying float shimmer;
void vertex(){
	float phase=INSTANCE_CUSTOM.x*TAU;
	float t=TIME*.72+phase;
	float a=t*1.8;
	mat2 spin=mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)));
	VERTEX.xz=spin*VERTEX.xz;
	NORMAL.xz=spin*NORMAL.xz;
	vec3 offset=vec3(cos(t),.22*sin(2.*t),sin(t))*INSTANCE_CUSTOM.y;
	VERTEX+=offset+vec3(0.,.11*sin(t*2.),0.);
	shimmer=.5+.5*sin(a);
}
void fragment(){
	float f=abs(dot(NORMAL,VIEW));
	ALBEDO=mix(vec3(.025,.43,.84),vec3(.18,.91,1.),f*f);
	EMISSION=vec3(.38,1.,1.)*(pow(1.-f,3.)+.26*shimmer);
}
