shader_type spatial;
render_mode unshaded, shadows_disabled;
uniform vec3 strength;
varying vec3 tint;
void vertex(){
	float i=float(INSTANCE_ID);
	float charge=strength.y;
	float t=TIME*(i<32. ? 1. : 0.)+strength.x*3.;
	float life=fract(t*.182+i*.7549);
	float a=i*2.39996+t*.33+strength.x*2.;
	float r=2.12+.89*sin(i*1.46)+.45*charge;
	float size=(.018+.024*charge)*sin(life*PI)*strength.z*(1.4+.68*sin(t*4.+i));
	if(i>=32.) size*=charge;
	VERTEX=VERTEX*size*vec3(1.,1.86,1.)+vec3(cos(a)*r,life*(4.4+1.9*charge),sin(a)*r);
	tint=cos(a)<0. ? vec3(1.,.51,1.6) : vec3(1.7,1.17,.47);
}
void fragment(){
	ALBEDO=tint;
}
