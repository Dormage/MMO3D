shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform int kind;
uniform sampler2D sand : filter_linear_mipmap,repeat_enable;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	float t=TIME;
	if(kind==1) {
		float wave=.63*breeze(w.xz,t)+.58*sin(w.x*2.7+w.z*.6+w.y*1.7-t*2.38)+.411*sin(w.x*4.04+w.y*2.7-t*3.47);
		VERTEX.z+=.119*wave;
		VERTEX.x+=.043*wave;
	} else if(kind==2) {
		VERTEX.x+=.124*(.74*breeze(w.xz,t)+.32*sin(w.y*1.4+w.z+t*1.76))*smoothstep(-2.,3.,w.y);
	} else if(kind==3) {
		VERTEX.y+=.023*sin(t*4.71+length(w.xz)*3.);
	} else if(kind==4) {
		float phase=6.283*fract(t*1.51+sin(dot(w.xz,vec2(.17,.14)))*12.5);
		VERTEX.y+=.108*sin(phase);
	}
}

void fragment() {
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=dot(NORMAL,up)<0.?-NORMAL:NORMAL;
	NORMAL=normalize(mix(n,up,kind==2?.4:.221));
	vec3 c=COLOR.rgb;
	vec4 g=texture(sand,(w.xz+vec2(.31,.761)*w.y)*.137);
	float brass=smoothstep(.04,.31,c.r-c.b)*smoothstep(.26,.64,c.g);
	c*=.77+.28*g.r+.2*g.b;
	vec3 shine=vec3(0.);
	if(kind==1 || kind==7) {
		float lace=abs(fract(w.x*2.2)-.5)+abs(fract((w.y-w.z)*1.311)-.5);
		if(kind==7) c=mix(c,vec3(1.,.66,.25),.57*(1.-smoothstep(.021,.071,abs(lace-.44))));
		c*=.91+.2*g.a;
	} else if(kind==3 || kind==4) {
		float r=length(w.xz-vec2(0.,18.5));
		float glint=sin((r-w.y)*17.-TIME*12.);
		c=mix(vec3(.141,.691,.8),vec3(.87,1.,1.),smoothstep(.46,1.,glint));
		shine=c*(kind==4?1.47:.934);
	} else if(kind==5) {
		shine=c*(2.76+.18*sin(TIME*4.+w.z*7.));
	} else if(kind==6) {
		vec3 h=normalize(VIEW+normalize(mat3(VIEW_MATRIX)*vec3(-.311,1.,.41)));
		shine+=vec3(.731,.914,.98)*pow(max(0.,dot(NORMAL,h)),21.);
	} else if(kind==8) {
		c*=.85+.246*sin(w.y*.53+g.r);
	}
	ALBEDO=c*.868;
	EMISSION=c*.35+vec3(.043,.029,.038)+shine+vec3(.241,.135,.036)*brass;
	ROUGHNESS=.865;
}
