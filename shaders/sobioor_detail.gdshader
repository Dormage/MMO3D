shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform int kind;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	if (kind==1) {
		float base=w.x>16. && w.z < -29. ? 3. : 0.;
		float wind=.035*min(1.,max(0.,w.y-base))*breeze(w.xz,TIME);
		VERTEX.xz+=vec2(wind,wind*.72);
	} else if (kind==2) {
		VERTEX.z+=.068*breeze(w.xz,TIME)+.042*sin(w.x*2.41+w.y*3.1+TIME*2.5);
	} else if (kind>=5) {
		vec3 pivot=vec3(-41.5,4.,-44.);
		float angle=kind==6 ? TIME*.37 : -TIME*.28;
		float c=cos(angle), s=sin(angle);
		if (kind!=5) VERTEX.xz=pivot.xz+mat2(vec2(c,s),vec2(-s,c))*(w.xz-pivot.xz);
		VERTEX.y+=sin(TIME*1.3)*.14;
	}
}

void fragment() {
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=dot(NORMAL,up)<0. ? -NORMAL : NORMAL;
	NORMAL=normalize(mix(n,up,kind==1?.46:.18));
	vec3 c=COLOR.rgb;
	vec4 g=texture(grain,(w.xz+vec2(.13,.74)*w.y)*.229);
	float age=.79+.35*g.r+.11*g.a-.22*(1.-smoothstep(.03,.16,g.b));
	ALBEDO=c*.73*age;
	EMISSION=c*.34*age+vec3(.034,.023,.037);
	if (kind==3) {
		ALBEDO=vec3(0.);
		EMISSION=c*(1.46+.33*sin(TIME*2.5+w.x*.71+w.z));
	} else if (kind==4) {
		ALBEDO*=.91+sin(w.y*1.9+g.r)*.09;
		EMISSION=c*.51+vec3(.076,.056,.084)*(1.-smoothstep(.16,.42,c.r));
	} else if (kind==5) {
		vec3 d=normalize(w-vec3(-41.5,4.,-44.));
		vec3 radial=mat3(VIEW_MATRIX)*d;
		float rim=1.-clamp(dot(radial,VIEW),0.,1.);
		float boil=texture(grain,d.xy*.35+d.z*.13+vec2(TIME*.028,-TIME*.067)).r;
		float edge=smoothstep(.22,.62,rim+.32*boil);
		ALBEDO=vec3(.02,.01,.03);
		EMISSION=mix(vec3(.13,.022,.035)*boil,vec3(1.,.139,.009),edge)
			+vec3(1.,.84,.14)*smoothstep(.44,.8,rim+.32*boil);
	} else if (kind>5) {
		EMISSION+=c*.35;
	}
	ROUGHNESS=.79;
}
