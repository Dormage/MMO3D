shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D stone : repeat_enable,filter_linear_mipmap;
uniform int kind;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	if(kind==1) {
		float wave=.65*breeze(w.xz,TIME)+.6*sin(w.x*2.6+w.z+w.y*1.83-TIME*3.1)+.33*sin(w.z*3.+TIME*6.23);
		VERTEX.xz+=vec2(.055,.107)*wave;
	}
}

void fragment() {
	if(!FRONT_FACING) NORMAL=-NORMAL;
	vec3 c=COLOR.rgb;
	vec4 g=texture(stone,(w.xz+vec2(.37,.79)*w.y)*.247);
	vec3 glow=vec3(.029,.029,.045);
	if(kind==2) {
		glow+=c*(2.3+.39*sin(w.x+TIME*5.)+.17*sin(w.z+TIME*11.));
	} else if(kind==1) {
		c*=.47+.41*g.r+.44*g.b;
		glow+=vec3(.36,.148,.037)*c.r;
	} else {
		c*=.44+.38*g.r+.55*g.b+.154*g.a;
		float rim=1.-abs(dot(NORMAL,VIEW));
		glow+=vec3(.094,.094,.122)*rim*rim;
		glow+=vec3(.25,.135,.047)*smoothstep(.085,.45,c.r-c.b);
	}
	ALBEDO=c;
	EMISSION=c*.25+glow;
	ROUGHNESS=.88;
}
