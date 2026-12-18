shader_type spatial;
render_mode unshaded, cull_disabled;
varying vec3 pigment;

void vertex(){
	float seed=INSTANCE_CUSTOM.x;
	float t=TIME*(.61+.28*seed)+seed*TAU;
	float hover=.5+.5*sin(t*2.7);
	float flap=.38+.84*sin(t*33.+1.5*sin(t*3.1));
	float radius=1.8+1.23*INSTANCE_CUSTOM.y+.52*sin(t*1.41);
	vec2 radial=vec2(cos(t),sin(t));
	vec2 tangent=vec2(-radial.y,radial.x);
	vec2 wing=VERTEX.xz;
	vec2 offset=radial*(radius+wing.x*cos(flap))+tangent*(.43*sin(2.4*t)-wing.y);
	VERTEX.xz=offset;
	VERTEX.y=.83+hover+.053*sin(t*22.)+abs(wing.x)*sin(flap);
	float rim=smoothstep(.138,.208,length(wing));
	vec3 dye=mix(vec3(1.,.51,.062),vec3(1.,.92,.45),INSTANCE_CUSTOM.z);
	pigment=mix(dye,vec3(.292,.105,.254),rim);
	pigment+=vec3(.21,.17,.1)*hover;
}

void fragment(){
	ALBEDO=pigment;
}
