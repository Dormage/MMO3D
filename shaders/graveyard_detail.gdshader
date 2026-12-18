shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
uniform int kind;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	float wind=sin(w.x*.76+w.z*.6+TIME*1.72);
	if(kind==1) {
		VERTEX.x+=.028*wind*sin(w.y*1.5);
		VERTEX.z+=.021*wind;
	} else if(kind==2) {
		VERTEX.z+=.091*sin(w.y*2.7+TIME*2.52+w.x*1.8)+.035*wind;
	} else if(kind==3) {
		float flare=sin(TIME*6.7+w.x*5.2+w.z*.9);
		VERTEX.x+=flare*.09*COLOR.r;
		VERTEX.y+=COLOR.r*(.153*wind+.11*flare);
	} else if(kind==4) {
		VERTEX.x+=.024*sin(TIME*8.6+w.z*2.5);
		VERTEX.y+=.018*wind;
	}
}

void fragment() {
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=dot(NORMAL,up)<0. ? -NORMAL : NORMAL;
	NORMAL=normalize(mix(n,up,kind==1?.51:.16));
	vec3 c=COLOR.rgb;
	if (kind==0 && abs(w.x-43.)<4.2 && abs(w.z+31.)<4.2) c*=.81;
	vec4 g=texture(grain,(w.xz+vec2(.13,.74)*w.y)*.331);
	ALBEDO=c*.73;
	EMISSION=c*.32+vec3(.014,.019,.031);
	if(kind==0) {
		float age=.778+g.r*.31+g.a*.14-.35*g.b;
		ALBEDO*=age;
		EMISSION*=age;
	} else if(kind==3 || kind==4 || kind==5) {
		float light=.93+.09*sin(w.x+TIME*1.62);
		if(kind!=5) light+=.17*sin(8.7*TIME+w.z);
		ALBEDO=vec3(0.);
		EMISSION=c*light*(kind==5?1.07:1.58);
	} else if(kind==6) {
		EMISSION=c*.61;
	} else if(kind==2) {
		ALBEDO*=.61+.62*g.r;
	}
	ROUGHNESS=.79;
}
